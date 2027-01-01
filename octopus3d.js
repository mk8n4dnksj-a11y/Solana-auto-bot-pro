
import * as THREE from "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js";

const container = document.getElementById("octopus3d");

if (!container) {
  console.error("Contenitore octopus3d non trovato");
} else {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color("#071329");

  const camera = new THREE.PerspectiveCamera(
    36,
    container.clientWidth / container.clientHeight,
    0.1,
    100
  );
  camera.position.set(0, 2.5, 10.8);
  camera.lookAt(0, 0.25, 0);

  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    alpha: false
  });

  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(container.clientWidth, container.clientHeight);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.2;
  container.appendChild(renderer.domElement);

  const coral = new THREE.MeshPhysicalMaterial({
    color: "#ff718f",
    roughness: 0.3,
    clearcoat: 0.85,
    clearcoatRoughness: 0.18
  });

  const coralLight = new THREE.MeshPhysicalMaterial({
    color: "#ffadbd",
    roughness: 0.3,
    clearcoat: 0.9
  });

  const suckerMat = new THREE.MeshPhysicalMaterial({
    color: "#ffd3df",
    roughness: 0.35,
    clearcoat: 0.7
  });

  const greenMat = new THREE.MeshPhysicalMaterial({
    color: "#18e6a0",
    emissive: "#087c53",
    emissiveIntensity: 0.5
  });

  const redMat = new THREE.MeshPhysicalMaterial({
    color: "#ff405f",
    emissive: "#8d1028",
    emissiveIntensity: 0.5
  });

  scene.add(new THREE.HemisphereLight("#dceaff", "#29304c", 2.2));

  const key = new THREE.DirectionalLight("#ffffff", 3);
  key.position.set(4, 7, 7);
  scene.add(key);

  const blue = new THREE.PointLight("#168bff", 35, 18);
  blue.position.set(-5, 2, 4);
  scene.add(blue);

  const purple = new THREE.PointLight("#b34cff", 25, 18);
  purple.position.set(5, 1, -3);
  scene.add(purple);

  const octopus = new THREE.Group();
  scene.add(octopus);

  // Testa grande e tondeggiante
  const head = new THREE.Mesh(
    new THREE.SphereGeometry(1.12, 64, 64),
    coral
  );
  head.scale.set(1.02, 1.08, 0.92);
  head.position.set(0, 1.15, 0);
  octopus.add(head);

  // Parte inferiore del viso
  const face = new THREE.Mesh(
    new THREE.SphereGeometry(0.82, 48, 48),
    coralLight
  );
  face.scale.set(1.12, 0.68, 0.8);
  face.position.set(0, 0.55, 0.18);
  octopus.add(face);

  // Occhi grandi e lucidi
  const eyes = [];

  function createEye(x) {
    const group = new THREE.Group();
    group.position.set(x, 0.82, 0.83);

    const white = new THREE.Mesh(
      new THREE.SphereGeometry(0.31, 40, 40),
      new THREE.MeshPhysicalMaterial({
        color: "#ffffff",
        roughness: 0.12
      })
    );
    white.scale.set(0.82, 1.12, 0.55);
    group.add(white);

    const iris = new THREE.Mesh(
      new THREE.SphereGeometry(0.205, 40, 40),
      new THREE.MeshPhysicalMaterial({
        color: "#5635a8",
        roughness: 0.16,
        clearcoat: 1
      })
    );
    iris.position.set(0, -0.015, 0.12);
    group.add(iris);

    const pupil = new THREE.Mesh(
      new THREE.SphereGeometry(0.145, 32, 32),
      new THREE.MeshPhysicalMaterial({
        color: "#08091b",
        roughness: 0.08
      })
    );
    pupil.position.set(0, -0.01, 0.22);
    group.add(pupil);

    const shine = new THREE.Mesh(
      new THREE.SphereGeometry(0.055, 20, 20),
      new THREE.MeshBasicMaterial({ color: "#ffffff" })
    );
    shine.position.set(-0.07, 0.095, 0.31);
    group.add(shine);

    octopus.add(group);
    eyes.push(group);
  }

  createEye(-0.39);
  createEye(0.39);

  // Sorriso
  const smile = new THREE.Mesh(
    new THREE.TorusGeometry(0.19, 0.035, 12, 32, Math.PI),
    new THREE.MeshBasicMaterial({ color: "#7d173c" })
  );
  smile.position.set(0, 0.37, 1.02);
  smile.rotation.z = Math.PI;
  octopus.add(smile);

  // Piccole guance
  const cheekMat = new THREE.MeshBasicMaterial({
    color: "#ff8ba7",
    transparent: true,
    opacity: 0.7
  });

  for (const x of [-0.72, 0.72]) {
    const cheek = new THREE.Mesh(
      new THREE.SphereGeometry(0.105, 24, 24),
      cheekMat
    );
    cheek.scale.set(1.35, 0.65, 0.3);
    cheek.position.set(x, 0.47, 0.86);
    octopus.add(cheek);
  }

  // Dieci tentacoli sottili
  const arms = [];
  const armLength = 2.65;

  function createTentacle(index) {
    const angle = (index / 10) * Math.PI * 2;
    const group = new THREE.Group();

    const start = new THREE.Vector3(
      Math.cos(angle) * 0.45,
      0.05,
      Math.sin(angle) * 0.38
    );

    const end = new THREE.Vector3(
      Math.cos(angle) * armLength,
      -0.45 + Math.sin(index * 1.4) * 0.18,
      Math.sin(angle) * armLength
    );

    const c1 = start.clone().lerp(end, 0.35);
    c1.y += 0.5;

    const c2 = start.clone().lerp(end, 0.75);
    c2.y -= 0.1;

    const curve = new THREE.CatmullRomCurve3([
      start, c1, c2, end
    ]);

    const geometry = new THREE.TubeGeometry(
      curve,
      64,
      0.085,
      12,
      false
    );

    const mesh = new THREE.Mesh(geometry, coral);
    group.add(mesh);

    // Ventose piccole e ravvicinate
    for (let j = 0; j < 13; j++) {
      const t = 0.16 + j * 0.055;
      const point = curve.getPoint(t);

      const sucker = new THREE.Mesh(
        new THREE.TorusGeometry(0.052, 0.016, 8, 14),
        suckerMat
      );

      sucker.position.copy(point);
      sucker.position.y -= 0.065;
      sucker.rotation.x = Math.PI / 2;
      group.add(sucker);
    }

    octopus.add(group);

    arms.push({
      group,
      mesh,
      phase: index * 0.63,
      active: false,
      detached: false,
      originalPosition: group.position.clone()
    });
  }

  for (let i = 0; i < 10; i++) {
    createTentacle(i);
  }

  // Stato delle posizioni
  function setSlotState(slot, pnl, active) {
    const arm = arms[slot];
    if (!arm) return;

    arm.active = Boolean(active);

    if (!active) {
      arm.mesh.material = coral;
    } else if (pnl > 0) {
      arm.mesh.material = greenMat;
    } else if (pnl < 0) {
      arm.mesh.material = redMat;
    } else {
      arm.mesh.material = coral;
    }
  }

  // Distacco dopo vendita confermata
  function detach(slot) {
    const arm = arms[slot];
    if (!arm || arm.detached) return;

    arm.detached = true;
    arm.active = false;
    arm.group.visible = false;

    setTimeout(() => {
      arm.group.visible = true;
      arm.group.position.copy(arm.originalPosition);
      arm.detached = false;
      arm.mesh.material = coral;
    }, 850);
  }

  function setRunning(value) {
    octopus.userData.running = Boolean(value);
  }

  // Animazione
  const clock = new THREE.Clock();

  function animate() {
    requestAnimationFrame(animate);

    const t = clock.getElapsedTime();
    const running = Boolean(octopus.userData.running);

    head.scale.y = 1.08 + Math.sin(t * 1.5) * 0.018;
    octopus.position.y = Math.sin(t * 1.3) * 0.035;
    octopus.rotation.y = Math.sin(t * 0.35) * 0.055;

    eyes.forEach((eye, i) => {
      eye.position.y =
        0.82 + Math.sin(t * 1.2 + i) * 0.008;
    });

    arms.forEach(arm => {
      if (arm.detached) return;

      const speed = running ? 1.8 : 0.55;
      const amplitude = running ? 0.10 : 0.035;

      arm.group.rotation.y =
        Math.sin(t * speed + arm.phase) * amplitude;

      arm.group.rotation.z =
        Math.cos(t * speed * 0.8 + arm.phase) *
        amplitude * 0.65;
    });

    renderer.render(scene, camera);
  }

  animate();

  const resizeObserver = new ResizeObserver(() => {
    const w = container.clientWidth;
    const h = container.clientHeight;
    if (!w || !h) return;

    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
  });

  resizeObserver.observe(container);

  window.octopus3D = {
    setSlotState,
    detach,
    setRunning
  };
}
