
import * as THREE from "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js";

const container = document.getElementById("octopus3d");

if (!container) {
  throw new Error("Contenitore octopus3d non trovato");
}

// SCENA
const scene = new THREE.Scene();
scene.background = new THREE.Color("#a8b7d0");

const camera = new THREE.PerspectiveCamera(
  34,
  container.clientWidth / container.clientHeight,
  0.1,
  100
);
camera.position.set(0, 2.1, 11.8);
camera.lookAt(0, 0.35, 0);

const renderer = new THREE.WebGLRenderer({
  antialias: true,
  alpha: false
});

renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(container.clientWidth, container.clientHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.25;
container.appendChild(renderer.domElement);

// MATERIALI
const skin = new THREE.MeshPhysicalMaterial({
  color: "#f653ae",
  roughness: 0.22,
  metalness: 0,
  clearcoat: 1,
  clearcoatRoughness: 0.12
});

const skinLight = new THREE.MeshPhysicalMaterial({
  color: "#ff83ca",
  roughness: 0.2,
  clearcoat: 1
});

const suckerMaterial = new THREE.MeshPhysicalMaterial({
  color: "#ff9bd5",
  roughness: 0.24,
  clearcoat: 1
});

const suckerInner = new THREE.MeshPhysicalMaterial({
  color: "#d93a91",
  roughness: 0.3
});

const whiteMaterial = new THREE.MeshPhysicalMaterial({
  color: "#ffffff",
  roughness: 0.1,
  clearcoat: 1
});

const irisMaterial = new THREE.MeshPhysicalMaterial({
  color: "#4c267c",
  roughness: 0.12,
  clearcoat: 1
});

const pupilMaterial = new THREE.MeshPhysicalMaterial({
  color: "#090719",
  roughness: 0.05,
  clearcoat: 1
});

const mouthMaterial = new THREE.MeshBasicMaterial({
  color: "#55112f"
});

const greenMaterial = new THREE.MeshPhysicalMaterial({
  color: "#16e6a0",
  emissive: "#087c53",
  emissiveIntensity: 0.55,
  clearcoat: 1,
  roughness: 0.22
});

const redMaterial = new THREE.MeshPhysicalMaterial({
  color: "#ff3158",
  emissive: "#8d1028",
  emissiveIntensity: 0.55,
  clearcoat: 1,
  roughness: 0.22
});

// LUCI
scene.add(new THREE.HemisphereLight("#ffffff", "#77718e", 2.3));

const keyLight = new THREE.DirectionalLight("#ffffff", 3.5);
keyLight.position.set(4, 7, 8);
scene.add(keyLight);

const fillLight = new THREE.PointLight("#ff75cf", 35, 20);
fillLight.position.set(-5, 3, 5);
scene.add(fillLight);

const rimLight = new THREE.PointLight("#9b75ff", 25, 20);
rimLight.position.set(5, 2, -4);
scene.add(rimLight);

// GRUPPO PRINCIPALE
const octopus = new THREE.Group();
scene.add(octopus);

// TESTA GRANDE, MORBIDA E BOMBATA
const head = new THREE.Mesh(
  new THREE.SphereGeometry(1.15, 96, 96),
  skin
);

head.scale.set(1.02, 1.22, 0.92);
head.position.set(0, 1.18, 0);
octopus.add(head);

// PARTE INFERIORE DELLA TESTA
const lowerHead = new THREE.Mesh(
  new THREE.SphereGeometry(0.82, 64, 64),
  skin
);

lowerHead.scale.set(1.15, 0.72, 0.95);
lowerHead.position.set(0, 0.43, 0.16);
octopus.add(lowerHead);

// RILIEVI SOPRA GLI OCCHI
function createEyeSocket(x) {
  const socket = new THREE.Mesh(
    new THREE.SphereGeometry(0.39, 48, 48),
    skinLight
  );

  socket.scale.set(0.9, 1.13, 0.48);
  socket.position.set(x, 0.93, 0.88);
  octopus.add(socket);

  const eye = new THREE.Group();
  eye.position.set(x, 0.91, 1.02);

  const white = new THREE.Mesh(
    new THREE.SphereGeometry(0.29, 48, 48),
    whiteMaterial
  );

  white.scale.set(0.83, 1.12, 0.55);
  eye.add(white);

  const iris = new THREE.Mesh(
    new THREE.SphereGeometry(0.205, 48, 48),
    irisMaterial
  );

  iris.position.set(0, -0.015, 0.115);
  eye.add(iris);

  const pupil = new THREE.Mesh(
    new THREE.SphereGeometry(0.15, 48, 48),
    pupilMaterial
  );

  pupil.position.set(0, -0.005, 0.215);
  eye.add(pupil);

  const shine = new THREE.Mesh(
    new THREE.SphereGeometry(0.065, 24, 24),
    new THREE.MeshBasicMaterial({ color: "#ffffff" })
  );

  shine.position.set(-0.075, 0.105, 0.31);
  eye.add(shine);

  const smallShine = new THREE.Mesh(
    new THREE.SphereGeometry(0.025, 16, 16),
    new THREE.MeshBasicMaterial({ color: "#ffffff" })
  );

  smallShine.position.set(0.07, -0.08, 0.31);
  eye.add(smallShine);

  octopus.add(eye);
  return eye;
}

const eyes = [
  createEyeSocket(-0.39),
createEyeSocket(0.39)
];

// BOCCA PICCOLA
const mouth = new THREE.Mesh(
  new THREE.SphereGeometry(0.13, 32, 32),
  mouthMaterial
);

mouth.scale.set(1.5, 0.42, 0.25);
mouth.position.set(0, 0.40, 1.02);
octopus.add(mouth);

// GUANCE
const cheekMaterial = new THREE.MeshBasicMaterial({
  color: "#ff9acb",
  transparent: true,
  opacity: 0.65
});

for (const x of [-0.75, 0.75]) {
  const cheek = new THREE.Mesh(
    new THREE.SphereGeometry(0.12, 32, 32),
    cheekMaterial
  );

  cheek.scale.set(1.5, 0.7, 0.3);
  cheek.position.set(x, 0.48, 0.91);
  octopus.add(cheek);
}

// VENTOSE SULLA TESTA
for (let i = 0; i < 15; i++) {
  const angle = (i / 15) * Math.PI * 2;

  const cup = new THREE.Mesh(
    new THREE.TorusGeometry(0.065, 0.022, 12, 24),
    suckerMaterial
  );

  cup.position.set(
    Math.cos(angle) * 0.83,
    1.65 + Math.sin(angle) * 0.30,
    Math.sin(angle) * 0.45
  );

  cup.rotation.x = Math.PI / 2;
  octopus.add(cup);

  const center = new THREE.Mesh(
    new THREE.SphereGeometry(0.035, 20, 20),
    suckerInner
  );

  center.position.copy(cup.position);
  center.position.z += 0.012;
  center.scale.set(1, 1, 0.3);
  octopus.add(center);
}

// DIECI TENTACOLI
const arms = [];

function createSucker(group, point, size) {
  const cup = new THREE.Mesh(
    new THREE.TorusGeometry(size, size * 0.32, 10, 20),
    suckerMaterial
  );

  cup.position.copy(point);
  cup.position.z += 0.105;
  group.add(cup);

  const center = new THREE.Mesh(
    new THREE.SphereGeometry(size * 0.62, 16, 16),
    suckerInner
  );

  center.position.copy(point);
  center.position.z += 0.115;
  center.scale.set(1, 1, 0.35);
  group.add(center);
}

function createTentacle(index) {
  const group = new THREE.Group();

  const angle = Math.PI + (index / 9) * Math.PI;

  const length = 2.1 + (index % 3) * 0.20;

  const start = new THREE.Vector3(
    Math.cos(angle) * 0.34,
    0.05,
    0.12
  );

  const middle = new THREE.Vector3(
    Math.cos(angle) * length * 0.60,
    Math.sin(angle) * length * 0.60 - 0.10,
    0.25
  );

  const end = new THREE.Vector3(
    Math.cos(angle) * length,
    Math.sin(angle) * length,
    0.12
  );

  const curlDirection = index % 2 === 0 ? 1 : -1;

  const curl = new THREE.Vector3(
    -Math.sin(angle) * 0.42 * curlDirection,
    0.36,
    0.10
  );

  const curve = new THREE.CatmullRomCurve3([
    start,
    new THREE.Vector3(
      start.x * 0.7 + middle.x * 0.3,
      start.y + 0.35,
      0.18
    ),
    middle,
    end,
    end.clone().add(curl)
  ]);

  const geometry = new THREE.TubeGeometry(
    curve,
    72,
    0.125,
    16,
    false
  );

  const mesh = new THREE.Mesh(geometry, skin);
  group.add(mesh);

  // VENTOSE LUNGO IL TENTACOLO
  for (let j = 0; j < 12; j++) {
    const t = 0.16 + j * 0.063;
    const point = curve.getPoint(t);

    const size = 0.045 + (j / 12) * 0.018;
    createSucker(group, point, size);
  }

  octopus.add(group);

  arms.push({
    group,
    mesh,
    phase: index * 0.58,
    active: false,
    detached: false,
    originalPosition: group.position.clone()
  });
}

for (let i = 0; i < 10; i++) {
  createTentacle(i);
}

// GESTIONE DELLE DIECI POSIZIONI
function setSlotState(slot, pnl, active) {
  const arm = arms[slot];
  if (!arm || arm.detached) return;

  arm.active = Boolean(active);

  if (!active) {
    arm.mesh.material = skin;
  } else if (pnl > 0) {
    arm.mesh.material = greenMaterial;
  } else if (pnl < 0) {
    arm.mesh.material = redMaterial;
  } else {
    arm.mesh.material = skin;
  }
}

// DISTACCO SOLO DOPO VENDITA CONFERMATA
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
    arm.mesh.material = skin;
  }, 850);
}

// STATO BOT
function setRunning(value) {
  octopus.userData.running = Boolean(value);
}

// ANIMAZIONE
const clock = new THREE.Clock();

function animate() {
  requestAnimationFrame(animate);

  const t = clock.getElapsedTime();
  const running = Boolean(octopus.userData.running);

  // Respiro leggero della testa
  head.scale.y = 1.22 + Math.sin(t * 1.4) * 0.012;

  octopus.position.y = Math.sin(t * 1.1) * 0.025;
  octopus.rotation.y = Math.sin(t * 0.3) * 0.025;

  eyes.forEach((eye, i) => {
    eye.position.y =
      0.91 + Math.sin(t * 1.2 + i) * 0.006;
  });

  // Movimento dei tentacoli
  arms.forEach(arm => {
    if (arm.detached) return;

    const speed = running ? 1.7 : 0.45;
    const amplitude = running ? 0.055 : 0.018;

    arm.group.rotation.z =
      Math.sin(t * speed + arm.phase) * amplitude;

    arm.group.rotation.y =
      Math.cos(t * speed * 0.8 + arm.phase) *
      amplitude * 0.65;
  });

  renderer.render(scene, camera);
}

animate();

// ADATTAMENTO SCHERMO
const resizeObserver = new ResizeObserver(() => {
  const width = container.clientWidth;
  const height = container.clientHeight;

  if (!width || !height) return;

  camera.aspect = width / height;
  camera.updateProjectionMatrix();

  renderer.setSize(width, height);
});

resizeObserver.observe(container);

// API UTILIZZATA DALLA DASHBOARD
window.octopus3D = {
  setSlotState,
  detach,
  setRunning
};
