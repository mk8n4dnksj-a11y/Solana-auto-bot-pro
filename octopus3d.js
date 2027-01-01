
import * as THREE from "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js";

const container = document.getElementById("octopus3d");

if (!container) {
  console.error("Contenitore #octopus3d non trovato");
} else {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color("#071329");

  const camera = new THREE.PerspectiveCamera(
    38,
    container.clientWidth / container.clientHeight,
    0.1,
    100
  );
  camera.position.set(0, 3.2, 10.5);
  camera.lookAt(0, 0.5, 0);

  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    alpha: false
  });

  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(container.clientWidth, container.clientHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  container.appendChild(renderer.domElement);

  const pink = new THREE.MeshPhysicalMaterial({
    color: "#f477ad",
    roughness: 0.32,
    metalness: 0.02,
    clearcoat: 0.75,
    clearcoatRoughness: 0.2
  });

  const pinkLight = new THREE.MeshPhysicalMaterial({
    color: "#ffb5d5",
    roughness: 0.28,
    clearcoat: 0.8
  });

  const suckerMaterial = new THREE.MeshPhysicalMaterial({
    color: "#ffd6e8",
    roughness: 0.4,
    clearcoat: 0.5
  });

  const greenMaterial = new THREE.MeshPhysicalMaterial({
    color: "#16e6a0",
    emissive: "#087e55",
    emissiveIntensity: 0.45,
    roughness: 0.3
  });

  const redMaterial = new THREE.MeshPhysicalMaterial({
    color: "#ff405e",
    emissive: "#8f102b",
    emissiveIntensity: 0.45,
    roughness: 0.3
  });

  const neutralMaterial = pink;

  scene.add(new THREE.HemisphereLight("#b8d8ff", "#14203a", 2));

  const keyLight = new THREE.DirectionalLight("#ffffff", 3);
  keyLight.position.set(4, 8, 6);
  keyLight.castShadow = true;
  scene.add(keyLight);

  const blueLight = new THREE.PointLight("#168bff", 35, 18);
  blueLight.position.set(-5, 2, 3);
  scene.add(blueLight);

  const purpleLight = new THREE.PointLight("#a34cff", 25, 16);
  purpleLight.position.set(5, 1, -3);
  scene.add(purpleLight);

  const octopus = new THREE.Group();
  scene.add(octopus);

  // Corpo principale
  const mantleGeometry = new THREE.SphereGeometry(1, 64, 48);
  const mantle = new THREE.Mesh(mantleGeometry, pink);
  mantle.scale.set(1.05, 1.35, 0.95);
  mantle.position.set(0, 1.55, 0);
  mantle.castShadow = true;
  mantle.receiveShadow = true;
  octopus.add(mantle);

  // Parte inferiore della testa
  const head = new THREE.Mesh(
    new THREE.SphereGeometry(0.9, 48, 36),
    pinkLight
  );
  head.scale.set(1.12, 0.75, 0.9);
  head.position.set(0, 0.65, 0.12);
  head.castShadow = true;
  octopus.add(head);

  // Occhi
  function createEye(x) {
    const eye = new THREE.Group();
    eye.position.set(x, 0.85, 0.78);

    const white = new THREE.Mesh(
      new THREE.SphereGeometry(0.25, 32, 32),
      new THREE.MeshPhysicalMaterial({
        color: "#fff7fb",
        roughness: 0.12
      })
    );
    white.scale.set(0.82, 1.12, 0.55);
    eye.add(white);

    const iris = new THREE.Mesh(
      new THREE.SphereGeometry(0.145, 32, 32),
      new THREE.MeshPhysicalMaterial({
        color: "#a52b70",
        roughness: 0.2
      })
    );
    iris.position.set(0, 0, 0.115);
    eye.add(iris);

    const pupil = new THREE.Mesh(
      new THREE.SphereGeometry(0.085, 32, 32),
      new THREE.MeshStandardMaterial({ color: "#080b18" })
    );
    pupil.position.set(0, 0, 0.2);
    eye.add(pupil);

    const shine = new THREE.Mesh(
      new THREE.SphereGeometry(0.035, 16, 16),
      new THREE.MeshBasicMaterial({ color: "#ffffff" })
    );
    shine.position.set(-0.045, 0.07, 0.27);
    eye.add(shine);

    octopus.add(eye);
  }

  createEye(-0.34);
  createEye(0.34);

  // Dieci tentacoli con ventose
  const arms = [];
  const armMaterials = [];
  const armLength = 3.1;

  function createTentacle(index) {
    const angle = (index / 10) * Math.PI * 2;
    const group = new THREE.Group();

    const start = new THREE.Vector3(
      Math.cos(angle) * 0.45,
      0.25,
      Math.sin(angle) * 0.45
    );

    const end = new THREE.Vector3(
      Math.cos(angle) * armLength,
      -0.65 + Math.sin(index * 1.7) * 0.25,
      Math.sin(angle) * armLength
    );

    const control1 = start.clone().lerp(end, 0.35);
    control1.y += 0.65;

    const control2 = start.clone().lerp(end, 0.72);
    control2.y -= 0.15;

    const curve = new THREE.CatmullRomCurve3([
      start,
      control1,
      control2,
      end
    ]);

    const geometry = new THREE.TubeGeometry(curve, 48, 0.13, 12, false);
    const mesh = new THREE.Mesh(geometry, neutralMaterial);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    group.add(mesh);

    // Ventose disposte lungo il tentacolo
    for (let j = 0; j < 11; j++) {
      const t = 0.18 + j * 0.065;
      const point = curve.getPoint(t);
      const tangent = curve.getTangent(t);

      const sucker = new THREE.Mesh(
        new THREE.TorusGeometry(0.075, 0.025, 8, 16),
        suckerMaterial
      );

      sucker.position.copy(point);
      sucker.position.y -= 0.09;
      sucker.quaternion.setFromUnitVectors(
        new THREE.Vector3(0, 0, 1),
        tangent
      );
      group.add(sucker);
    }

    group.position.set(0, 0, 0);
    octopus.add(group);

    arms.push({
      group,
      mesh,
      baseRotation: angle,
      active: false,
      detached: false,
      phase: index * 0.7,
      originalPosition: group.position.clone()
    });

    armMaterials.push(mesh);
  }

  for (let i = 0; i < 10; i++) {
    createTentacle(i);
  }

  // Stato controllato dal backend: 0-9
  function setSlotState(slot, pnl, active) {
    const arm = arms[slot];
    if (!arm) return;

    arm.active = Boolean(active);

    if (!active) {
      arm.mesh.material = neutralMaterial;
      return;
    }

    arm.mesh.material =
      pnl > 0 ? greenMaterial :
      pnl < 0 ? redMaterial :
      neutralMaterial;
  }

  // Distacco solo dopo un evento SELL confermato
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
      arm.mesh.material = neutralMaterial;
    }, 850);
  }

  function setRunning(value) {
    octopus.userData.running = Boolean(value);
  }

  // Animazione continua e fluida
  const clock = new THREE.Clock();

  function animate() {
    requestAnimationFrame(animate);

    const time = clock.getElapsedTime();
    const running = Boolean(octopus.userData.running);

    mantle.scale.y = 1.35 + Math.sin(time * 1.5) * 0.025;
    octopus.rotation.y = Math.sin(time * 0.35) * 0.08;

    arms.forEach((arm, i) => {
      if (!arm.detached) {
        const speed = running ? 1.8 : 0.45;
        arm.group.rotation.y =
          Math.sin(time * speed + arm.phase) * (running ? 0.09 : 0.025);

        arm.group.rotation.z =
          Math.cos(time * speed * 0.8 + arm.phase) *
          (running ? 0.055 : 0.015);
      }
    });

    renderer.render(scene, camera);
  }

  animate();

  // Adattamento alle dimensioni della dashboard
  const resizeObserver = new ResizeObserver(() => {
    const width = container.clientWidth;
    const height = container.clientHeight;
    if (!width || !height) return;

    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height);
  });

  resizeObserver.observe(container);

  // Interfaccia per la dashboard
  window.octopus3D = {
    setSlotState,
    detach,
    setRunning
  };
}
