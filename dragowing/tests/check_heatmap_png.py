"""Exercise the built page in a local ChromeDriver session (stdlib only)."""
import json
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import Request, urlopen


def command(method, path, data=None):
    body = None if data is None else json.dumps(data).encode()
    request = Request("http://127.0.0.1:9515" + path, data=body, method=method,
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=40) as response:
        return json.load(response)["value"]


CHECK = """
const done = arguments[0];
(async () => {
  let canvases = 0;
  const create = document.createElement.bind(document);
  document.createElement = (tag, ...args) => {
    if (tag === "canvas") canvases++;
    return create(tag, ...args);
  };

  // 1. Pure grid PNG export (axes unchecked): exact 512x128 and transparent null cell
  document.querySelector("#export-axes").checked = false;
  document.querySelector("#source").value = "[[1,null]]";
  document.querySelector("form").requestSubmit();
  if (canvases || !document.querySelector("#view svg")) throw Error("expected SVG-only redraw");
  if (document.querySelector("#raster").hidden) throw Error("PNG action is hidden");
  let downloadPromise = new Promise(resolve => {
    HTMLAnchorElement.prototype.click = function () { resolve([this.download, this.href]); };
  });
  document.querySelector("#size").value = "512";
  document.querySelector("#png").click();
  let [name, url] = await downloadPromise;
  let blob = await (await fetch(url)).blob();
  let image = await createImageBitmap(blob);
  if (canvases !== 1 || name !== "heatmap.png" || blob.type !== "image/png" ||
      image.width !== 512 || image.height !== 128) throw Error("PNG download or dimensions: " + image.width + "x" + image.height);
  let ctx = new OffscreenCanvas(512, 128).getContext("2d");
  ctx.drawImage(image, 0, 0);
  if (ctx.getImageData(10, 10, 1, 1).data[3] !== 255 ||
      ctx.getImageData(500, 10, 1, 1).data[3] !== 0) throw Error("missing cell transparency");

  // 2. Labeled SVG/PNG export (axes checked) + CSV sample + transpose + zmin/zmax + cell click + Base64
  document.querySelector("#export-axes").checked = true;
  document.querySelector("[data-sample='csv']").click();
  if (!document.querySelector("#status").textContent.includes("3行 × 3列")) throw Error("CSV parse failed");
  if (!document.querySelector("#view svg").textContent.includes("朝")) throw Error("missing axis labels in SVG");

  document.querySelector("#palette").value = "cividis";
  document.querySelector("#palette").dispatchEvent(new Event("change"));
  if (!document.querySelector("#status").textContent.includes("Cividis")) throw Error("palette switch failed");

  document.querySelector("#transpose").click();
  document.querySelector("#zmin").value = "0";
  document.querySelector("#zmax").value = "40";
  document.querySelector("#zmax").dispatchEvent(new Event("change"));
  if (!document.querySelectorAll("#stats .ui-stat-value")[1].textContent.includes("0 – 40")) throw Error("zmin/zmax failed");

  const firstCell = document.querySelector("#view rect[data-cell]");
  firstCell.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  if (!document.querySelector("#cell-info").textContent.includes("選択セル")) throw Error("cell inspector failed");

  document.querySelector("#reverse-palette").click();
  const scene = await (await fetch(document.querySelector('a[download="scene.json"]').href)).json();
  const layer = scene.layers[0];
  const stops = ["#FEE838", "#BBAE6F", "#7C7B78", "#414D6B", "#00224E"];
  if (JSON.stringify(layer.palette) !== JSON.stringify(stops)) throw Error("scene lost the reversed palette");
  const preview = [...document.querySelectorAll("#view rect[data-cell]")].map(rect => rect.getAttribute("fill"));
  const restored = [...pswbImageStudio.svg(scene).matchAll(/fill="([^"]+)"><title>/g)].map(match => match[1]);
  if (JSON.stringify(preview) !== JSON.stringify(restored)) throw Error("Image Studio colors differ from preview");

  document.querySelector("#base64").click();
  for (let i = 0; i < 40 && !document.querySelector("#b64text").value; i++) {
    await new Promise(r => setTimeout(r, 50));
  }
  if (!document.querySelector("#b64text").value.startsWith("data:image/png;base64,")) {
    throw Error("Base64 PNG export failed");
  }

  // 3. PSWB theme switch
  const themeSel = document.querySelector("[data-ui-theme-switch]");
  themeSel.value = "github-like";
  themeSel.dispatchEvent(new Event("change"));
  if (document.body.dataset.uiTheme !== "github-like") throw Error("PSWB theme switch failed");

  // 4. Wide matrix stays inside mobile viewport (no document-level horizontal overflow)
  const wideRow = Array.from({ length: 24 }, (_, i) => i);
  document.querySelector("#source").value = JSON.stringify([wideRow, wideRow]);
  document.querySelector("#format").value = "json";
  document.querySelector("form").requestSubmit();
  if (document.documentElement.scrollWidth > window.innerWidth) {
    throw Error("horizontal overflow on mobile: " + document.documentElement.scrollWidth + " > " + window.innerWidth);
  }

  // 5. The shared parser sees the selected trace; the scene retains original source.
  document.querySelector("#transpose").checked = false;
  document.querySelector("#flip-y").checked = false;
  document.querySelector("#zmin").value = "";
  document.querySelector("#zmax").value = "";
  const original = {data:[null,{type:"scatter",x:[0]}, {type:"heatmap",z:[[1,null,3]],x:["a","b","c"],y:["row"]}]};
  document.querySelector("#source").value = JSON.stringify(original);
  document.querySelector("form").requestSubmit();
  const shared = await (await fetch(document.querySelector('a[download="scene.json"]').href)).json();
  if (JSON.stringify(shared.source) !== JSON.stringify(original) ||
      JSON.stringify(shared.layers[0].z) !== "[[1,null,3]]" ||
      JSON.stringify(shared.layers[0].xlabels) !== '["a","b","c"]') throw Error("shared matrix parser lost data or original source");
  document.querySelector("#source").value = "[[1,2],[3]]";
  document.querySelector("form").requestSubmit();
  if (!document.querySelector("#status").hasAttribute("data-error") ||
      document.querySelector('a[download="scene.json"]')) throw Error("ragged matrix was accepted");

  done("ok");
})().catch(error => done(String(error)));
"""


def main():
    driver = subprocess.Popen(["chromedriver", "--port=9515"])
    try:
        for _ in range(100):
            try:
                command("GET", "/status")
                break
            except URLError:
                time.sleep(0.1)
        session = command("POST", "/session", {"capabilities": {"alwaysMatch": {
            "browserName": "chrome", "goog:chromeOptions": {"args": ["--headless", "--no-sandbox"]}
        }}})["sessionId"]
        path = "/session/" + session
        try:
            command("POST", path + "/window/rect", {"width": 390, "height": 844})
            command("POST", path + "/url", {"url": Path(sys.argv[1]).resolve().as_uri()})
            result = command("POST", path + "/execute/async", {"script": CHECK, "args": []})
            assert result == "ok", result
        finally:
            command("DELETE", path)
    finally:
        driver.terminate()
        driver.wait()


if __name__ == "__main__":
    main()
