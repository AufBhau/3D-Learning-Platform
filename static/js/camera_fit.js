(function (global) {
  "use strict";

  function baseFitDistance(object3d, camera, padding) {
    if (!object3d || !camera || typeof THREE === "undefined") {
      return 1;
    }

    object3d.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(object3d);
    if (box.isEmpty()) {
      return 1;
    }

    const size = box.getSize(new THREE.Vector3());
    const sphere = box.getBoundingSphere(new THREE.Sphere());
    const radius = Math.max(sphere.radius, 0.001);
    const vFov = THREE.MathUtils.degToRad(camera.fov || 50);
    const aspect = Math.max(Number(camera.aspect) || 1, 0.01);
    const hFov = 2 * Math.atan(Math.tan(vFov / 2) * aspect);

    // Bounding sphere covers width, height and depth from any orbit angle.
    const distV = radius / Math.sin(vFov / 2);
    const distH = radius / Math.sin(hFov / 2);

    // Axis extents catch wide or flat models on narrow viewports, where the
    // horizontal field of view is the tighter constraint.
    const halfWidth = Math.max(size.x, size.z) / 2;
    const halfHeight = Math.max(size.y, size.z) / 2;
    const distBoxV = halfHeight / Math.tan(vFov / 2);
    const distBoxH = halfWidth / Math.tan(hFov / 2);

    const pad = padding == null ? 1.25 : padding;
    return Math.max(distV, distH, distBoxV, distBoxH, 0.1) * pad;
  }

  global.LearningPlatformCameraFit = {
    baseFitDistance: baseFitDistance,
  };
})(window);
