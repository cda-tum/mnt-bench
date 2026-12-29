from __future__ import annotations

import argparse
import io
import logging
import os
from contextlib import ExitStack
from datetime import datetime, timezone
from importlib import resources
from pathlib import Path
from typing import TYPE_CHECKING
from zipfile import BadZipFile

import humanize
from flask import Flask, abort, cli, jsonify, make_response, render_template, request, send_file
from werkzeug.exceptions import ServiceUnavailable

from mnt.bench.backend import BENCHMARK_ARCHIVE_ASSET, BENCHMARK_ARCHIVE_SHA256, Backend, layout_preview_data

if TYPE_CHECKING:  # pragma: no cover
    from collections.abc import Sequence

    from flask import Response


class Server:
    def __init__(
        self,
        target_location: str,
        skip_question: bool = False,
        activate_logging: bool = False,
    ) -> None:
        self.backend = Backend()

        self.target_location = str(Path(target_location).expanduser().resolve())
        self.backend.layout_dimensions = self.backend.read_layout_dimensions_from_json(
            str(resources.files("mnt.bench") / "static" / "files")
        )

        res_zip = self.backend.read_mntbench_all_zip(self.target_location, skip_question)
        if not res_zip:
            msg = f"Error while reading {BENCHMARK_ARCHIVE_ASSET}."
            raise RuntimeError(msg)

        if not self.backend.init_database():
            msg = "Error while initializing the database."
            raise RuntimeError(msg)

        self.activate_logging = activate_logging

        if self.activate_logging:
            logging.basicConfig(filename=Path(self.target_location) / "downloads.log", level=logging.INFO)
        global SERVER  # noqa: PLW0603
        SERVER = self


app = Flask(__name__, static_url_path="/mntbench")
SERVER: Server = None  # type: ignore[assignment]
PREFIX = "/mntbench"


@app.route(f"{PREFIX}/", methods=["POST", "GET"])
@app.route(f"{PREFIX}/index", methods=["POST", "GET"])
def index() -> str:
    """Render the benchmark explorer with library statistics."""
    database = SERVER.backend.database
    assert database is not None
    return render_template(
        "index.html",
        trindade=SERVER.backend.trindade,
        fontes=SERVER.backend.fontes,
        iscas=SERVER.backend.iscas,
        epfl=SERVER.backend.epfl,
        library_stats={
            "layouts": int((database["level"] == "gate").sum()),
            "functions": len(
                SERVER.backend.trindade + SERVER.backend.fontes + SERVER.backend.iscas + SERVER.backend.epfl
            ),
        },
    )


@app.route(f"{PREFIX}/get_pre_gen", methods=["POST", "GET"])
def download_pre_gen_zip() -> Response:
    if SERVER.activate_logging:
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H-%M-%S")
        app.logger.info("###### Start ######")
        app.logger.info("Timestamp: %s", timestamp)
        app.logger.info("Download of pre-generated zip")
        app.logger.info("###### End ######")

    archive = SERVER.backend.mntbench_all_zip
    if archive is None or archive.filename is None or archive.fp is None:
        abort(503, "The benchmark archive is unavailable.")
    # Open an independent stream for each request. A symlink or cache update may
    # have changed the path since startup, so compare the open files before serving.
    with ExitStack() as stack:
        try:
            stream = stack.enter_context(Path(archive.filename).open("rb"))
            info = os.fstat(stream.fileno())
        except OSError as error:
            msg = "The benchmark archive is unavailable. Restart MNT Bench to reload it."
            raise ServiceUnavailable(msg) from error
        if not SERVER.backend.archive_matches_index(info):
            abort(503, "The benchmark archive changed. Restart MNT Bench to verify it.")
        response = send_file(
            stream,
            as_attachment=True,
            mimetype="application/zip",
            download_name="MNTBench_all.zip",
            conditional=False,
            last_modified=info.st_mtime,
            etag=BENCHMARK_ARCHIVE_SHA256,
        )
        # Flask can only infer the length and range support from a pathname.
        response.content_length = info.st_size
        response.make_conditional(request, accept_ranges=True, complete_length=info.st_size)
        stack.pop_all()  # The response now owns the stream.
        return response


@app.route(f"{PREFIX}/download", methods=["POST", "GET"])
def download_data() -> str | Response:
    """Triggers the downloading process of all benchmarks according to the user's input."""
    if request.method == "POST":
        selected_action = request.form["button"]
        if selected_action == "submit":
            data = request.form
            prepared_data = SERVER.backend.prepare_form_input(data)
            table = SERVER.backend.get_updated_table(prepared_data)
            file_paths = SERVER.backend.get_selected_file_paths(table)
            timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H-%M-%S")

            if SERVER.activate_logging:
                app.logger.info("###### Start ######")
                app.logger.info("Timestamp: %s", timestamp)
                app.logger.info("Prepared_data: %s", prepared_data)
                app.logger.info("Download started: %s", len(file_paths))
                app.logger.info("###### End ######")

            if file_paths:
                archive = SERVER.backend.mntbench_all_zip
                if (
                    archive is None
                    or archive.fp is None
                    or not SERVER.backend.archive_matches_index(os.fstat(archive.fp.fileno()))
                ):
                    abort(503, "The benchmark archive changed. Restart MNT Bench to verify it.")
                return app.response_class(
                    SERVER.backend.generate_zip_ephemeral_chunks(file_paths),
                    mimetype="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="MNTBench_{timestamp}.zip"'},
                    direct_passthrough=True,
                )

        elif selected_action == "submitTable":
            try:
                prepared_data = SERVER.backend.prepare_form_input(request.form)
                raw_table = SERVER.backend.get_updated_table(prepared_data)
                table = SERVER.backend.prettify_table(raw_table)

                # Get the selected format from the form
                format_type = request.form["format"]

                # Convert DataFrame to the selected format
                if format_type == "csv":
                    content_type = "text/csv"
                    file_extension = "csv"
                    file_data = table.to_csv(index=False)
                elif format_type == "excel":
                    content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    file_extension = "xlsx"
                    # Use BytesIO to create an in-memory Excel file
                    excel_file = io.BytesIO()
                    table.to_excel(excel_file, index=False, engine="openpyxl")  # Specify the engine as openpyxl
                    file_data = excel_file.getvalue()
                elif format_type in {"jsonl", "json"}:  # Older forms submit "json" for JSON Lines.
                    content_type = "application/x-ndjson"
                    file_extension = "jsonl"
                    file_data = table.to_json(orient="records", lines=True)
                else:
                    e = f"Unsupported format: {format_type}"
                    return render_template("error.html", error_message=str(e))

                # Set up the response
                response = make_response(file_data)
                response.headers["Content-Type"] = content_type
                response.headers["Content-Disposition"] = f"attachment; filename=table.{file_extension}"

                return response
            except Exception as e:
                return render_template("error.html", error_message=str(e))
        else:
            return render_template("error.html", error_message="Invalid button selected!")

    return index()


@app.get(f"{PREFIX}/iwls93.zip")
def download_iwls93() -> Response:
    """Stream the network-only collection from the verified library archive."""
    backend = SERVER.backend
    archive = backend.mntbench_all_zip
    if archive is None or not set(backend.iwls93_files).issubset(archive.namelist()):
        abort(404)
    try:
        return app.response_class(
            backend.generate_zip_ephemeral_chunks(backend.iwls93_files),
            mimetype="application/zip",
            headers={"Content-Disposition": 'attachment; filename="MNTBench_IWLS93.zip"'},
            direct_passthrough=True,
        )
    except (OSError, BadZipFile) as exc:
        raise ServiceUnavailable(
            description="The benchmark archive is unavailable. Restart MNT Bench to reload it."
        ) from exc


@app.get(f"{PREFIX}/preview/<name>")
def layout_preview(name: str) -> Response:
    """Serve a bounded tile map without expanding the benchmark archive on a request."""
    drawing = layout_preview_data(name)
    if drawing is None:
        abort(404)
    return jsonify(drawing)


@app.route(f"{PREFIX}/legal")
def legal() -> str:
    """Return the legal.html file."""
    return render_template("legal.html")


@app.route(f"{PREFIX}/description")
def description() -> str:
    """Return the description.html file in which the file formats are described."""
    return render_template("description.html")


@app.route(f"{PREFIX}/get_num_benchmarks", methods=["POST"])
def get_num_benchmarks() -> Response:
    data = request.form
    prepared_data = SERVER.backend.prepare_form_input(data)
    raw_table = SERVER.backend.get_updated_table(prepared_data)
    size_compressed = humanize.naturalsize(raw_table["size_compressed"].sum())
    size_uncompressed = humanize.naturalsize(raw_table["size_uncompressed"].sum())
    table = SERVER.backend.prettify_table(raw_table)

    return jsonify(
        {
            "num_selected": len(raw_table),
            "table": table.to_html(classes="data", header="true", index=False),
            "size_compressed": size_compressed,
            "size_uncompressed": size_uncompressed,
        }
    )


def start_server(
    skip_question: bool = False,
    activate_logging: bool = False,
    target_location: str | None = None,
    debug_flag: bool = False,
) -> None:
    if not target_location:
        target_location = str(Path.home() / ".mntbench")

    Server(
        target_location=target_location,
        skip_question=skip_question,
        activate_logging=activate_logging,
    )
    print(
        f"Server is hosted at http://127.0.0.1:5001{PREFIX}/",
        "To stop it, interrupt the process (for example, with Ctrl+C).\n",
    )

    # This line avoid the startup-message from flask
    cli.show_server_banner = lambda *_args: None

    if not activate_logging:
        log = logging.getLogger("werkzeug")
        log.disabled = True

    app.run(debug=debug_flag, port=5001)


def main(argv: Sequence[str] | None = None) -> None:
    """Run the local MNT Bench viewer."""
    parser = argparse.ArgumentParser(description="Run the local MNT Bench viewer.")
    parser.add_argument("--skip-question", action="store_true", help="Download missing benchmarks without prompting.")
    parser.add_argument("--activate-logging", action="store_true", help="Log benchmark downloads.")
    parser.add_argument("--target-location", help=f"Directory for {BENCHMARK_ARCHIVE_ASSET}.")
    parser.add_argument("--debug", action="store_true", help="Enable Flask debug mode.")
    args = parser.parse_args(argv)
    start_server(
        skip_question=args.skip_question,
        activate_logging=args.activate_logging,
        target_location=args.target_location,
        debug_flag=args.debug,
    )


if __name__ == "__main__":
    main()
