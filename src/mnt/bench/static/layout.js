// The index contains tile classes and incoming edges, never uploaded markup.
const showPreview = (() => {
  const panel = document.getElementById("preview-frame");
  const canvas = document.getElementById("tile-map");
  const message = document.getElementById("preview-message");
  const caption = document.getElementById("map-scale");
  const fit = document.getElementById("fit-map");
  const enlarge = document.getElementById("enlarge-map");
  const shrink = document.getElementById("shrink-map");
  const colors = ["", "#8ba0be", "#506989", "#2858ac", "#0b8374", "#b54368"];
  let request;
  let scale = 1;

  function zoom(next) {
    const ratio = next / scale;
    const x = panel.scrollLeft + panel.clientWidth / 2;
    const y = panel.scrollTop + panel.clientHeight / 2;
    scale = next;
    canvas.style.width = scale * 100 + "%";
    panel.scrollLeft = x * ratio - panel.clientWidth / 2;
    panel.scrollTop = y * ratio - panel.clientHeight / 2;
    shrink.disabled = fit.disabled = canvas.hidden || scale === 1;
    enlarge.disabled = canvas.hidden || scale === 4;
    fit.textContent = scale === 1 ? "Fit" : scale + "× · Fit";
  }
  fit.onclick = () => zoom(1);
  enlarge.onclick = () => zoom(scale * 2);
  shrink.onclick = () => zoom(scale / 2);

  function draw({ width, height, tiles, links, step, hexagonal, labels }) {
    const ctx = canvas.getContext("2d");
    const hex = hexagonal && step === 1;
    const dy = hex ? Math.sqrt(3) / 2 : 1;
    const columns = width + (hex ? .5 : 0);
    const unit = Math.min(canvas.width / (columns + 1), canvas.height / (height * dy + 1));
    const x = (i) => (i % width + .5 + (hex && Math.floor(i / width) % 2 === 0 ? .5 : 0)) * unit;
    const y = (i) => (Math.floor(i / width) + .5) * dy * unit;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.save();
    ctx.translate((canvas.width - columns * unit) / 2, (canvas.height - height * dy * unit) / 2);
    ctx.lineWidth = Math.max(2, unit * .075);
    ctx.lineCap = "round";
    ctx.strokeStyle = colors[1];
    // Each group of nine bits corresponds to a 3 × 3 neighborhood. The upper group marks elevated wires.
    links.forEach((mask, i) => {
      for (let bit = 0; mask; mask >>= 1, bit++) {
        if (!(mask & 1)) continue;
        const j = i + (Math.floor((bit % 9) / 3) - 1) * width + (bit % 3 - 1);
        ctx.setLineDash(bit >= 9 ? [unit * .12, unit * .12] : []);
        ctx.beginPath();
        ctx.moveTo(x(i), y(i));
        ctx.lineTo(x(j), y(j));
        ctx.stroke();
      }
    });
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = "600 " + unit * .22 + "px system-ui";
    tiles.forEach((kind, i) => {
      if (!kind) return;
      const cx = x(i), cy = y(i);
      ctx.fillStyle = colors[kind];
      if (step > 1) {
        ctx.fillRect(cx - unit / 2, cy - unit / 2, unit, unit);
      } else if (kind < 3) {
        ctx.beginPath();
        ctx.arc(cx, cy, unit * (kind === 1 ? .105 : .15), 0, Math.PI * 2);
        ctx.fill();
      } else {
        const gate = kind === 3;
        ctx.beginPath();
        ctx.roundRect(cx - .4 * unit, cy - .32 * unit, unit * .8, unit * .64, (gate ? .13 : .32) * unit);
        ctx.fill();
        if (unit >= 45) {
          ctx.fillStyle = "#fff";
          ctx.fillText(gate ? labels[i] || "G" : kind === 4 ? "IN" : "OUT", cx, cy, unit * .65);
        }
      }
    });
    ctx.restore();
    caption.textContent = step === 1
      ? (hex ? "Even-row hexagonal" : "Cartesian") + " grid." + (tiles.includes(2) ? " Dashed lines show upper wires." : "")
      : "Overview grouped into " + step + " × " + step + " tiles. Gates and ports take priority over wires.";
  }

  document.getElementById("file-dialog").addEventListener("close", () => request?.abort());
  return async (url) => {
    request?.abort();
    request = new AbortController();
    const { signal } = request;
    canvas.hidden = true;
    caption.textContent = "";
    message.textContent = "Drawing layout…";
    zoom(1);
    try {
      const response = await fetch(url, { signal });
      if (!response.ok) throw new Error();
      const drawing = await response.json();
      if (signal.aborted) return;
      draw(drawing);
      message.textContent = "";
      canvas.hidden = false;
      zoom(1);
    } catch {
      if (!signal.aborted) message.textContent = "Preview unavailable. The file details are still available below.";
    }
  };
})();
