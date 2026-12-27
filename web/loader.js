// Downloads Pyodide and the game, starts it and keeps the saves in localStorage.
(() => {
  // Static hosts may treat .whl and .zip specially, so build.py ships them as .bin.
  const RENAMED_FILES = {
    "python_stdlib.zip": "stdlib.bin",
    pygame_ce: "pygame.bin",
    "regex-": "regex.bin",
  };
  const SAVED_FILES = [
    "/home/pyodide/.local/share/retux/save_slots.json",
    "/home/pyodide/.config/retux/config.json",
  ];
  const STORAGE_PREFIX = "retux:";
  const SAVE_INTERVAL_MS = 3000;
  const BASE_URL = new URL("./", document.baseURI).href;

  const stage = document.getElementById("stage");
  const canvas = document.getElementById("canvas");
  const cover = document.getElementById("cover");
  const message = document.getElementById("message");
  const progress = document.getElementById("progress");
  const playButton = document.getElementById("play");
  const fullscreenButton = document.getElementById("fullscreen");

  const originalFetch = window.fetch.bind(window);

  function shippedUrl(url) {
    for (const [originalName, shippedName] of Object.entries(RENAMED_FILES)) {
      if (url.includes(originalName)) {
        return new URL(shippedName, BASE_URL).href;
      }
    }
    return url;
  }

  function contentType(url, response) {
    // Streaming WebAssembly compilation requires exactly this type.
    if (url.endsWith(".wasm")) {
      return "application/wasm";
    }
    return response.headers.get("Content-Type") || "application/octet-stream";
  }

  function countDownloadedBytes(stream) {
    const counter = new TransformStream({
      transform(chunk, controller) {
        progress.value += chunk.length;
        controller.enqueue(chunk);
      },
    });
    return stream.pipeThrough(counter);
  }

  // Pyodide downloads its own files with fetch, so this is the only place where
  // their names and the progress bar can be handled.
  window.fetch = async (request, options) => {
    const url = shippedUrl(String(request.url || request));
    const response = await originalFetch(url, options);
    if (!response.ok || !response.body) {
      return response;
    }
    return new Response(countDownloadedBytes(response.body), {
      status: response.status,
      headers: { "Content-Type": contentType(url, response) },
    });
  };

  // web_main.py uses these two on every frame.
  window.nextFrame = () =>
    new Promise((resolve) => requestAnimationFrame(() => resolve()));
  window.hideCover = () => {
    cover.hidden = true;
  };

  function storeSaves(pyodide) {
    for (const path of SAVED_FILES) {
      // The game creates the files only when it saves for the first time.
      if (!pyodide.FS.analyzePath(path).exists) {
        continue;
      }
      try {
        const content = pyodide.FS.readFile(path, { encoding: "utf8" });
        localStorage.setItem(STORAGE_PREFIX + path, content);
      } catch (error) {
        console.warn(`Could not store ${path}:`, error);
      }
    }
  }

  function restoreSaves(pyodide) {
    for (const path of SAVED_FILES) {
      try {
        const content = localStorage.getItem(STORAGE_PREFIX + path);
        if (content) {
          pyodide.FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
          pyodide.FS.writeFile(path, content);
        }
      } catch (error) {
        console.warn(`Could not restore ${path}:`, error);
      }
    }
  }

  async function downloadGame() {
    const response = await fetch("game.bin");
    if (!response.ok) {
      throw new Error(`game.bin: HTTP ${response.status}`);
    }
    return response.arrayBuffer();
  }

  async function preparePyodide() {
    const pyodide = await loadPyodide({
      indexURL: BASE_URL,
      stdout: (line) => console.log(line),
      stderr: (line) => console.warn(line),
    });
    pyodide.canvas.setCanvas2D(canvas);
    await pyodide.loadPackage(["pygame-ce", "regex"]);
    return pyodide;
  }

  async function runGame(pyodide) {
    const saveTimer = setInterval(() => storeSaves(pyodide), SAVE_INTERVAL_MS);
    try {
      await pyodide.runPythonAsync(`
        import sys
        sys.path.insert(0, "/game")
        import web_main
        web_main.main()
      `);
    } finally {
      clearInterval(saveTimer);
      storeSaves(pyodide);
    }
  }

  function showLoading() {
    playButton.hidden = true;
    progress.hidden = false;
    message.textContent = "Ladataan…";
  }

  function showEnding(text) {
    message.textContent = text;
    progress.hidden = true;
    playButton.textContent = "Käynnistä uudelleen";
    playButton.onclick = () => location.reload();
    playButton.hidden = false;
    cover.hidden = false;
  }

  function lastLine(error) {
    // Python errors contain the whole traceback; the last line says what failed.
    return String(error.message || error)
      .trim()
      .split("\n")
      .pop();
  }

  async function play() {
    if (!("Suspending" in WebAssembly)) {
      message.textContent =
        "Tämä selain ei tue tekniikkaa, jota peli tarvitsee (WebAssembly JSPI). " +
        "Avaa sivu tietokoneen Chromella tai Edgellä.";
      return;
    }
    showLoading();
    try {
      const [gameArchive, pyodide] = await Promise.all([
        downloadGame(),
        preparePyodide(),
      ]);
      pyodide.unpackArchive(gameArchive, "zip", { extractDir: "/" });
      restoreSaves(pyodide);
      message.textContent = "Käynnistetään peliä…";
      canvas.focus();
      await runGame(pyodide);
      showEnding("Peli päättyi.");
    } catch (error) {
      console.error(error);
      showEnding(`Peli pysähtyi virheeseen: ${lastLine(error)}`);
    }
  }

  async function enterFullscreen() {
    try {
      await stage.requestFullscreen();
    } catch (error) {
      console.warn("Fullscreen is not available:", error);
    }
    canvas.focus();
  }

  playButton.onclick = play;
  fullscreenButton.onclick = enterFullscreen;
})();
