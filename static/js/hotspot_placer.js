(function () {
  "use strict";

  const viewerEl = document.getElementById("placer-viewer");
  const loadingEl = document.getElementById("placer-loading");
  const statusEl = document.getElementById("placer-status");
  const configEl = document.getElementById("placer-config");
  const formEl = document.getElementById("hotspot-form");

  if (!viewerEl || !configEl || typeof THREE === "undefined") {
    return;
  }

  const config = JSON.parse(configEl.textContent);
  const MODEL_ORIENTATION = config.modelOrientation || { x: 0, y: 0, z: 0 };
  const CAMERA_ZOOM = config.cameraZoom || { distance: 1, min: 0.25, max: 6 };
  const inputX = document.getElementById("id_position_x");
  const inputY = document.getElementById("id_position_y");
  const inputZ = document.getElementById("id_position_z");

  let scene;
  let camera;
  let renderer;
  let controls;
  let currentModel = null;
  let annotationGroup = new THREE.Group();
  let previewMarker = null;
  let raycaster = new THREE.Raycaster();
  let pointer = new THREE.Vector2();
  let pointerDown = null;
  let placed = false;
  let userMovedCamera = false;

  function setStatus(message, ok) {
    if (!statusEl) return;
    statusEl.textContent = message;
    statusEl.classList.toggle("is-ok", Boolean(ok));
  }

  function setLoading(message, showSpinner) {
    if (!loadingEl) return;
    loadingEl.style.display = "flex";
    if (showSpinner) {
      loadingEl.innerHTML =
        '<div class="loader"></div><p>' + message + "</p>";
    } else {
      loadingEl.innerHTML = "<p>" + message + "</p>";
    }
  }

  function hideLoading() {
    if (loadingEl) loadingEl.style.display = "none";
  }

  function roundCoord(value) {
    return Math.round(Number(value) * 1000) / 1000;
  }

  function writeCoords(x, y, z) {
    if (inputX) inputX.value = String(roundCoord(x));
    if (inputY) inputY.value = String(roundCoord(y));
    if (inputZ) inputZ.value = String(roundCoord(z));
    placed = true;
    setStatus(
      "Position set — add a title and description, then save.",
      true
    );
  }

  function viewerSize() {
    const width = Math.max(viewerEl.clientWidth, 1);
    const height = Math.max(viewerEl.clientHeight, 1);
    return { width: width, height: height };
  }

  function estimateMarkerScale() {
    // Match the lesson viewer: relative to model size only (no large absolute min).
    if (!currentModel) return 0.03;
    const size = new THREE.Box3()
      .setFromObject(currentModel)
      .getSize(new THREE.Vector3());
    const maxDim = Math.max(size.x, size.y, size.z) || 1;
    return maxDim * 0.008;
  }

  function ensurePreviewMarker() {
    if (previewMarker) return previewMarker;
    const scale = estimateMarkerScale();
    previewMarker = new THREE.Mesh(
      new THREE.SphereGeometry(scale * 1.15, 18, 18),
      new THREE.MeshStandardMaterial({
        color: 0xa78bfa,
        emissive: 0x5b21b6,
        metalness: 0.15,
        roughness: 0.3,
      })
    );
    previewMarker.visible = false;
    annotationGroup.add(previewMarker);
    return previewMarker;
  }

  function movePreview(x, y, z) {
    const marker = ensurePreviewMarker();
    marker.position.set(x, y, z);
    marker.visible = true;
  }

  function createExistingMarkers() {
    while (annotationGroup.children.length) {
      const child = annotationGroup.children[0];
      annotationGroup.remove(child);
    }
    previewMarker = null;

    if (currentModel && annotationGroup.parent !== currentModel) {
      currentModel.add(annotationGroup);
    }

    const scale = estimateMarkerScale();
    const editingId = config.editingId;
    (config.annotations || []).forEach(function (annotation) {
      if (editingId && annotation.id === editingId) {
        return;
      }
      const marker = new THREE.Mesh(
        new THREE.SphereGeometry(scale, 16, 16),
        new THREE.MeshStandardMaterial({
          color: 0x22d3ee,
          emissive: 0x0e7490,
          metalness: 0.1,
          roughness: 0.35,
        })
      );
      marker.position.set(
        Number(annotation.x) || 0,
        Number(annotation.y) || 0,
        Number(annotation.z) || 0
      );
      annotationGroup.add(marker);
    });
    if (currentModel) {
      currentModel.updateMatrixWorld(true);
    }
  }

  function initScene() {
    scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0f172a);

    const size = viewerSize();
    camera = new THREE.PerspectiveCamera(
      45,
      size.width / size.height,
      0.1,
      2000
    );
    camera.position.set(3, 2, 5);

    renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(size.width, size.height, false);
    renderer.outputEncoding = THREE.sRGBEncoding;
    viewerEl.appendChild(renderer.domElement);

    controls = new THREE.OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.addEventListener("start", function () {
      userMovedCamera = true;
    });

    scene.add(new THREE.HemisphereLight(0xffffff, 0x334155, 0.9));
    const key = new THREE.DirectionalLight(0xffffff, 1);
    key.position.set(5, 8, 4);
    scene.add(key);
    const fill = new THREE.DirectionalLight(0xa5b4fc, 0.4);
    fill.position.set(-4, 2, -3);
    scene.add(fill);

    renderer.domElement.addEventListener("pointerdown", onPointerDown);
    renderer.domElement.addEventListener("pointerup", onPointerUp);
    window.addEventListener("resize", onResize);

    if (typeof ResizeObserver !== "undefined") {
      const observer = new ResizeObserver(function () {
        onResize();
      });
      observer.observe(viewerEl);
    }

    animate();
  }

  function computeBaseFit(object3d) {
    if (
      window.LearningPlatformCameraFit &&
      typeof window.LearningPlatformCameraFit.baseFitDistance === "function"
    ) {
      return window.LearningPlatformCameraFit.baseFitDistance(object3d, camera, 1.25);
    }
    const box = new THREE.Box3().setFromObject(object3d);
    const size = box.getSize(new THREE.Vector3());
    const maxDim = Math.max(size.x, size.y, size.z) || 1;
    const fitHeightDistance =
      maxDim / (2 * Math.tan((Math.PI * camera.fov) / 360));
    const fitWidthDistance = fitHeightDistance / Math.max(camera.aspect, 0.01);
    return Math.max(fitHeightDistance, fitWidthDistance) * 1.25;
  }

  function fitCameraToObject(object3d) {
    if (!object3d || !camera || !controls) return;

    const box = new THREE.Box3().setFromObject(object3d);
    if (box.isEmpty()) return;

    const center = box.getCenter(new THREE.Vector3());
    const baseFit = computeBaseFit(object3d);

    const distanceFactor = Math.max(Number(CAMERA_ZOOM.distance) || 1, 0.05);
    let minFactor = Math.max(Number(CAMERA_ZOOM.min) || 0.25, 0.05);
    let maxFactor = Math.max(Number(CAMERA_ZOOM.max) || 6, 0.1);
    if (minFactor > maxFactor) {
      const swap = minFactor;
      minFactor = maxFactor;
      maxFactor = swap;
    }
    const clamped = Math.min(Math.max(distanceFactor, minFactor), maxFactor);
    const distance = baseFit * clamped;
    userMovedCamera = false;

    camera.near = Math.max(distance / 100, 0.01);
    camera.far = Math.max(distance * 100, 100);
    camera.updateProjectionMatrix();
    const dir = new THREE.Vector3(0.45, 0.28, 1).normalize();
    camera.position.copy(center).add(dir.multiplyScalar(distance));
    controls.target.copy(center);
    controls.minDistance = baseFit * minFactor;
    controls.maxDistance = baseFit * maxFactor;
    controls.update();
  }

  function applyModelOrientation(root) {
    const deg = THREE.MathUtils.degToRad;
    root.rotation.set(
      deg(Number(MODEL_ORIENTATION.x) || 0),
      deg(Number(MODEL_ORIENTATION.y) || 0),
      deg(Number(MODEL_ORIENTATION.z) || 0)
    );
  }

  function mountModel(object3d) {
    if (currentModel) {
      scene.remove(currentModel);
    }
    if (annotationGroup.parent) {
      annotationGroup.parent.remove(annotationGroup);
    }
    const root = new THREE.Group();
    root.add(object3d);
    root.add(annotationGroup);
    applyModelOrientation(root);
    scene.add(root);
    currentModel = root;
  }

  function addPlaceholderModel() {
    const group = new THREE.Group();
    const body = new THREE.Mesh(
      new THREE.BoxGeometry(1.4, 0.5, 0.9),
      new THREE.MeshStandardMaterial({
        color: 0x6366f1,
        metalness: 0.2,
        roughness: 0.45,
      })
    );
    const dome = new THREE.Mesh(
      new THREE.SphereGeometry(0.35, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2),
      new THREE.MeshStandardMaterial({
        color: 0x22d3ee,
        metalness: 0.1,
        roughness: 0.35,
      })
    );
    dome.position.y = 0.25;
    group.add(body);
    group.add(dome);
    mountModel(group);
  }

  function afterModelReady() {
    onResize();
    fitCameraToObject(currentModel);
    createExistingMarkers();
    applyInitialPosition();
    // Layout may settle a frame later after flex sizing
    window.requestAnimationFrame(function () {
      onResize();
      fitCameraToObject(currentModel);
    });
  }

  function loadModel(url) {
    const loader = new THREE.GLTFLoader();
    loader.load(
      url,
      function (gltf) {
        mountModel(gltf.scene);
        hideLoading();
        afterModelReady();
      },
      undefined,
      function (error) {
        console.error("Failed to load model:", error);
        setLoading(
          "Could not load this 3D model. Showing a placeholder you can still click.",
          false
        );
        addPlaceholderModel();
        afterModelReady();
      }
    );
  }

  function applyInitialPosition() {
    const initial = config.initialPosition;
    if (!initial) return;
    const x = Number(initial.x) || 0;
    const y = Number(initial.y) || 0;
    const z = Number(initial.z) || 0;
    writeCoords(x, y, z);
    movePreview(x, y, z);
    setStatus("Existing position loaded — click the model to move it.", true);
  }

  function onPointerDown(event) {
    if (event.button !== 0) return;
    pointerDown = { x: event.clientX, y: event.clientY };
  }

  function onPointerUp(event) {
    if (event.button !== 0 || !pointerDown || !currentModel) {
      pointerDown = null;
      return;
    }

    const dx = event.clientX - pointerDown.x;
    const dy = event.clientY - pointerDown.y;
    pointerDown = null;
    if (dx * dx + dy * dy > 36) {
      return;
    }

    const rect = renderer.domElement.getBoundingClientRect();
    pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);

    const hits = raycaster.intersectObject(currentModel, true);
    if (!hits.length) {
      setStatus("No surface hit — try clicking directly on the model.", false);
      return;
    }

    // Store local coords on the oriented root so hotspots follow model rotation.
    const point = currentModel.worldToLocal(hits[0].point.clone());
    writeCoords(point.x, point.y, point.z);
    movePreview(point.x, point.y, point.z);
  }

  function onResize() {
    if (!camera || !renderer) return;
    const size = viewerSize();
    camera.aspect = size.width / size.height;
    camera.updateProjectionMatrix();
    renderer.setSize(size.width, size.height, false);
    if (!userMovedCamera && currentModel) {
      fitCameraToObject(currentModel);
    }
  }

  function animate() {
    requestAnimationFrame(animate);
    if (controls) controls.update();
    if (renderer && scene && camera) {
      renderer.render(scene, camera);
    }
  }

  if (formEl) {
    formEl.addEventListener("submit", function (event) {
      if (!placed && !config.initialPosition) {
        event.preventDefault();
        setStatus("Click the model first to set the hotspot position.", false);
        return;
      }
      if (!inputX.value || !inputY.value || !inputZ.value) {
        event.preventDefault();
        setStatus("Click the model first to set the hotspot position.", false);
      }
    });
  }

  initScene();

  if (config.modelUrl) {
    setLoading("Loading 3D model…", true);
    loadModel(config.modelUrl);
  } else {
    setLoading(
      "No model on this lesson yet — using a placeholder. Upload a .glb on the lesson edit page for real placement.",
      false
    );
    addPlaceholderModel();
    afterModelReady();
  }
})();
