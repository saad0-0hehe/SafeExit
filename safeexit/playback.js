// Project a point with the same matrices as Plotly's 3D annotations.
function transform(matrix, point) {
  return [0, 1, 2, 3].map(i =>
    matrix[i] * point[0] + matrix[i + 4] * point[1] +
    matrix[i + 8] * point[2] + matrix[i + 12] * point[3]);
}

function project(scene, point) {
  const camera = scene.glplot.cameraParams;
  const scaled = point.map((value, i) => value * scene.dataScale[i]);
  const model = transform(camera.model, [...scaled, 1]);
  const view = transform(camera.view, model);
  const clip = transform(camera.projection, view);
  return [clip[0] / clip[3], clip[1] / clip[3]];
}

export default function mount({ parentElement, data }) {
  const container = parentElement.host.closest(".st-key-" + data.container);
  const marker = parentElement.querySelector(".sx-walker");
  const controls = parentElement.querySelector(".sx-playback");
  const buttons = controls.querySelectorAll("button");
  const points = data.points;
  marker.hidden = true;
  buttons.forEach(button => button.setAttribute("aria-pressed", "false"));
  let chart, scene;
  let position = 0;
  let speed = 0;
  let previous = 0;
  let animation = 0;
  let started = false;
  let canvas, root;

  function measure() {
    canvas = scene.glplot.canvas.getBoundingClientRect();
    root = container.getBoundingClientRect();
  }

  function draw() {
    if (!started || !scene?.glplot) return;
    const i = Math.floor(position);
    const next = points[Math.min(i + 1, points.length - 1)];
    const point = points[i].map((v, j) => v + (next[j] - v) * (position - i));
    const [x, y] = project(scene, point);
    marker.hidden = !Number.isFinite(x + y) || Math.abs(x) > 1 || Math.abs(y) > 1;
    const left = canvas.left - root.left + (x + 1) * canvas.width / 2;
    const top = canvas.top - root.top + (1 - y) * canvas.height / 2;
    marker.style.transform = "translate3d(" + left + "px," + top + "px,0) translate(-50%,-50%)";
  }

  function tick(now) {
    position = Math.min(points.length - 1, position + Math.max(0, now - previous) * speed / data.frameMs);
    previous = now;
    draw();
    if (position < points.length - 1) {
      animation = requestAnimationFrame(tick);
    } else {
      speed = 0;
      buttons.forEach(button => button.setAttribute("aria-pressed", "false"));
    }
  }

  function changeSpeed(event) {
    const button = event.target.closest("button");
    if (!button || !scene?.glplot) return;
    cancelAnimationFrame(animation);
    speed = Number(button.dataset.speed);
    buttons.forEach(item => item.setAttribute("aria-pressed", String(item === button)));
    if (!speed) return;
    if (position >= points.length - 1) position = 0;
    started = true;
    previous = performance.now();
    draw();
    animation = requestAnimationFrame(tick);
  }

  // Streamlit mounts the graph and this component independently.
  function attach() {
    chart = container?.querySelector(".js-plotly-plot");
    scene = chart?._fullLayout?.scene?._scene;
    if (!scene?.glplot?.canvas) return;
    observer.disconnect();
    measure();
    resize.observe(container);
    chart.on("plotly_relayout", draw);
    chart.on("plotly_relayouting", draw);
    chart.on("plotly_afterplot", draw);
    controls.addEventListener("click", changeSpeed);
  }

  const observer = new MutationObserver(attach);
  const resize = new ResizeObserver(() => {
    measure();
    draw();
  });
  if (container) observer.observe(container, { childList: true, subtree: true });
  attach();
  return () => {
    observer.disconnect();
    resize.disconnect();
    cancelAnimationFrame(animation);
    controls.removeEventListener("click", changeSpeed);
    for (const name of ["plotly_relayout", "plotly_relayouting", "plotly_afterplot"]) {
      chart?.removeListener?.(name, draw);
    }
  };
}
