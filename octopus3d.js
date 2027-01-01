import * as THREE from "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js";

const container = document.getElementById("octopus3d");
if (!container) throw new Error("Contenitore 3D non trovato");

container.innerHTML = "";
container.style.background =
  "radial-gradient(ellipse at 50% 40%, #35466e 0%, #111b38 65%, #080e20 100%)";

const scene = new THREE.Scene();
scene.background = null;

const camera = new THREE.PerspectiveCamera(36, 1, 0.1, 100);
camera.position.set(0, 1.25, 11.5);
camera.lookAt(0, 0.15, 0);

const renderer = new THREE.WebGLRenderer({
  antialias: true,
  alpha: true,
  powerPreference: "high-performance"
});

renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.2;
renderer.domElement.style.width = "100%";
renderer.domElement.style.height = "100%";
renderer.domElement.style.display = "block";
container.appendChild(renderer.domElement);

// MATERIALI
const pink = new THREE.MeshPhysicalMaterial({
  color: 0xf653ad,
  roughness: 0.2,
  metalness: 0,
  clearcoat: 1,
  clearcoatRoughness: 0.08
});

const lightPink = new THREE.MeshPhysicalMaterial({
  color: 0xff9bd2,
  roughness: 0.2,
  clearcoat: 1
});

const suckerPink = new THREE.MeshPhysicalMaterial({
  color: 0xffb5df,
  roughness: 0.25,
  clearcoat: 1
});

const suckerDark = new THREE.MeshPhysicalMaterial({
  color: 0xd83b91,
  roughness: 0.3
});

const white = new THREE.MeshPhysicalMaterial({
  color: 0xffffff,
  roughness: 0.12,
  clearcoat: 1
});

const iris = new THREE.MeshPhysicalMaterial({
  color: 0x54267f,
  roughness: 0.12,
  clearcoat: 1
});

const pupil = new THREE.MeshPhysicalMaterial({
  color: 0x080615,
  roughness: 0.08,
  clearcoat: 1
});

const mouthMaterial = new THREE.MeshBasicMaterial({
  color: 0x68143d
});

const green = new THREE.MeshPhysicalMaterial({
  color: 0x12e99c,
  emissive: 0x087d50,
  emissiveIntensity: 0.65,
  roughness: 0.2,
  clearcoat: 1
});

const red = new THREE.MeshPhysicalMaterial({
  color: 0xff315c,
  emissive: 0x8c102c,
  emissiveIntensity: 0.6,
  roughness: 0.2,
  clearcoat: 1
});

// LUCI
scene.add(new THREE.HemisphereLight(0xffffff, 0x77718e, 2.4));

const keyLight = new THREE.DirectionalLight(0xffffff, 3.8);
keyLight.position.set(-3, 7, 8);
scene.add(keyLight);

const frontLight = new THREE.PointLight(0xff9bd8, 45, 18);
frontLight.position.set(0, 2, 6);
scene.add(frontLight);

const rimLight = new THREE.PointLight(0x8870ff, 35, 18);
rimLight.position.set(4, 3, -4);
scene.add(rimLight);

const octopus = new THREE.Group();
scene.add(octopus);

// TESTA
const head = new THREE.Mesh(
  new THREE.SphereGeometry(1.15, 96, 96),
  pink
);
head.scale.set(1.12, 1.2, 0.94);
head.position.set(0, 1.05, 0);
octopus.add(head);

// PARTE INFERIORE
const lowerHead = new THREE.Mesh(
  new THREE.SphereGeometry(0.82, 72, 72),
  pink
);
lowerHead.scale.set(1.16, 0.68, 0.96);
lowerHead.position.set(0, 0.28, 0.15);
octopus.add(lowerHead);

// OCCHI
function createEye(x) {
  const socket = new THREE.Mesh(
    new THREE.SphereGeometry(0.39, 48, 48),
    lightPink
  );
  socket.scale.set(0.98, 1.15, 0.5);
  socket.position.set(x, 0.84, 0.83);
  octopus.add(socket);

  const eye = new THREE.Group();
  eye.position.set(x, 0.82, 0.98);

  const eyeball = new THREE.Mesh(
    new THREE.SphereGeometry(0.29, 48, 48),
    white
  );
  eyeball.scale.set(0.86, 1.12, 0.55);
  eye.add(eyeball);

  const irisMesh = new THREE.Mesh(
    new THREE.SphereGeometry(0.205, 48, 48),
    iris
  );
  irisMesh.position.set(0, -0.015, 0.12);
  eye.add(irisMesh);

  const pupilMesh = new THREE.Mesh(
    new THREE.SphereGeometry(0.15, 48, 48),
    pupil
  );
  pupilMesh.position.set(0, -0.005, 0.22);
  eye.add(pupilMesh);

  const shine = new THREE.Mesh(
    new THREE.SphereGeometry(0.06, 24, 24),
    new THREE.MeshBasicMaterial({ color: 0xffffff })
  );
  shine.position.set(-0.075, 0.105, 0.315);
  eye.add(shine);

  const shine2 = new THREE.Mesh(
    new THREE.SphereGeometry(0.025, 16, 16),
    white
  );
  shine2.position.set(0.075, -0.08, 0.315);
  eye.add(shine2);

  octopus.add(eye);
  return eye;
}

const eyes = [createEye(-0.4), createEye(0.4)];

// SOPRACCIGLIA
function addCurve(points, material, radius) {
  const curve = new THREE.CatmullRomCurve3(
    points.map(p => new THREE.Vector3(...p))
  );

  const mesh = new THREE.Mesh(
    new THREE.TubeGeometry(curve, 32, radius, 10, false),
    material
  );

  octopus.add(mesh);
}

addCurve(
  [[-0.72, 1.22, 0.91], [-0.48, 1.31, 0.94], [-0.22, 1.23, 0.94]],
  pink,
  0.055
);

addCurve(
  [[0.22, 1.23, 0.94], [0.48, 1.31, 0.94], [0.72, 1.22, 0.91]],
  pink,
  0.055
);

// SORRISO
addCurve(
  [
    [-0.22, 0.35, 1.01],
    [-0.11, 0.29, 1.04],
    [0, 0.28, 1.05],
    [0.11, 0.29, 1.04],
    [0.22, 0.35, 1.01]
  ],
  mouthMaterial,
  0.035
);

// GUANCE
for (const x of [-0.76, 0.76]) {
  const cheek = new THREE.Mesh(
    new THREE.SphereGeometry(0.12, 32, 32),
    new THREE.MeshBasicMaterial({
      color: 0xffa4d1,
      transparent: true,
      opacity: 0.7
    })
  );

  cheek.scale.set(1.5, 0.7, 0.3);
  cheek.position.set(x, 0.42, 0.91);
  octopus.add(cheek);
}

// VENTOSE SULLA TESTA
for (let i = 0; i < 16; i++) {
  const a = (i / 16) * Math.PI * 2;

  const cup = new THREE.Mesh(
    new THREE.TorusGeometry(0.055, 0.018, 12, 24),
    suckerPink
  );

  cup.position.set(
    Math.cos(a) * 0.85,
    1.55 + Math.sin(a) * 0.3,
    0.45
  );

  octopus.add(cup);
}

// GEOMETRIA TENTACOLO
function createArmGeometry(curve, radius) {
  const segments = 72;
  const sides = 14;
  const frames = curve.computeFrenetFrames(segments, false);

  const positions = [];
  const normals = [];
  const uvs = [];
  const indices = [];

  for (let i = 0; i <= segments; i++) {
    const t = i / segments;
    const point = curve.getPointAt(t);
    const taper = Math.max(0.13, 1 - t * 0.86);
    const r = radius * taper;

    for (let j = 0; j <= sides; j++) {
      const v = (j / sides) * Math.PI * 2;

      const normal = new THREE.Vector3()
        .copy(frames.normals[i])
        .multiplyScalar(Math.cos(v))
        .addScaledVector(frames.binormals[i], Math.sin(v));

      const vertex = point.clone().addScaledVector(normal, r);

      positions.push(vertex.x, vertex.y, vertex.z);
      normals.push(normal.x, normal.y, normal.z);
      uvs.push(t, j / sides);

      if (i < segments && j < sides) {
        const a = i * (sides + 1) + j;
        const b = a + sides + 1;

        indices.push(a, b, a + 1, b, b + 1, a + 1);
      }
    }
  }

  const geometry = new THREE.BufferGeometry();

  geometry.setAttribute(
    "position",
    new THREE.Float32BufferAttribute(positions, 3)
  );

  geometry.setAttribute(
    "normal",
    new THREE.Float32BufferAttribute(normals, 3)
  );

  geometry.setAttribute(
    "uv",
    new THREE.Float32BufferAttribute(uvs, 2)
  );

  geometry.setIndex(indices);

  return geometry;
}

// DIECI TENTACOLI
const arms = [];

function addSuckers(group, curve) {
  for (let j = 0; j < 11; j++) {
    const t = 0.2 + j * 0.061;
    const point = curve.getPointAt(t);
    const size = 0.045 * (1 - t * 0.35);

    const cup = new THREE.Mesh(
      new THREE.TorusGeometry(size, size * 0.3, 10, 18),
      suckerPink
    );

    cup.position.copy(point);
    cup.position.z += 0.105;
    group.add(cup);

    const center = new THREE.Mesh(
      new THREE.SphereGeometry(size * 0.55, 14, 14),
      suckerDark
    );

    center.position.copy(point);
    center.position.z += 0.11;
    center.scale.set(1, 1, 0.35);
    group.add(center);
  }
}

function createTentacle(index) {
  const angle = Math.PI + (index / 9) * Math.PI;
  const length = 2.25 + (index % 3) * 0.12;

  const start = new THREE.Vector3(
    Math.cos(angle) * 0.42,
    -0.08,
    0.12
  );

  const middle = new THREE.Vector3(
    Math.cos(angle) * length * 0.62,
    Math.sin(angle) * length * 0.62 - 0.12,
    0.18
  );

  const end = new THREE.Vector3(
    Math.cos(angle) * length,
    Math.sin(angle) * length,
    0.1
  );

  const curl = new THREE.Vector3(
    -Math.sin(angle) * 0.38,
    0.34,
    0.08
  );

  const curve = new THREE.CatmullRomCurve3([
    start,
    new THREE.Vector3(
      start.x * 0.7 + middle.x * 0.3,
      start.y + 0.35,
      0.16
    ),
    middle,
    end,
    end.clone().add(curl)
  ]);

  const group = new THREE.Group();

  const mesh = new THREE.Mesh(
    createArmGeometry(curve, 0.14),
    pink
  );

  group.add(mesh);
  addSuckers(group, curve);
  octopus.add(group);

  arms.push({
    group,
    mesh,
    phase: index * 0.55,
    index,
    detached: false,
    action: null,
    originalPosition: group.position.clone()
  });
}

for (let i = 0; i < 10; i++) {
  createTentacle(i);
}

// STATO DEI TENTACOLI
function setSlotState(slot, pnl, active) {
  const arm = arms[slot];

  if (!arm || arm.detached) return;

  if (!active) {
    arm.mesh.material = pink;
  } else if (pnl > 0) {
    arm.mesh.material = green;
  } else if (pnl < 0) {
    arm.mesh.material = red;
  } else {
    arm.mesh.material = pink;
  }
}

// MOVIMENTO ACQUISTO REGISTRATO DAL MOTORE
function triggerBuy(slot) {
  const arm = arms[slot];

  if (!arm || arm.detached) return;

  // Un nuovo acquisto sostituisce l'eventuale animazione precedente.
  arm.action = {
    type: "buy",
    started: clock.getElapsedTime(),
    duration: 1.15
  };
}

// DISTACCO SOLO ALLA CHIUSURA REGISTRATA
function detach(slot) {
  const arm = arms[slot];

  if (!arm || arm.detached) return;

  arm.detached = true;
  arm.action = null;
  arm.group.visible = false;

  setTimeout(() => {
    arm.group.visible = true;
    arm.group.position.copy(arm.originalPosition);
    arm.group.rotation.set(0, 0, 0);
    arm.detached = false;
    arm.mesh.material = pink;
  }, 850);
}

function setRunning(value) {
  octopus.userData.running = Boolean(value);
}

// ANIMAZIONE
const clock = new THREE.Clock();

function animate() {
  requestAnimationFrame(animate);

  const t = clock.getElapsedTime();
  const running = Boolean(octopus.userData.running);

  head.scale.y = 1.2 + Math.sin(t * 1.4) * 0.012;
  octopus.position.y = Math.sin(t * 1.1) * 0.025;
  octopus.rotation.y = Math.sin(t * 0.3) * 0.025;

  eyes.forEach((eye, i) => {
    eye.position.y = 0.82 + Math.sin(t * 1.2 + i) * 0.006;
  });

  arms.forEach(arm => {
    if (arm.detached) return;

    const speed = running ? 1.6 : 0.45;
    const movement = running ? 0.045 : 0.016;

    let actionRotation = 0;
    let actionLift = 0;

    // Movimento speciale esclusivamente dopo un BUY registrato.
    if (arm.action && arm.action.type === "buy") {
      const progress =
        (t - arm.action.started) / arm.action.duration;

      if (progress >= 1) {
        arm.action = null;
      } else {
        const envelope = Math.sin(Math.PI * progress);
        const direction = arm.index % 2 === 0 ? 1 : -1;

        actionRotation = direction * 0.48 * envelope;
        actionLift = 0.16 * envelope;
      }
    }

    arm.group.rotation.z =
      Math.sin(t * speed + arm.phase) * movement +
      actionRotation;

    arm.group.rotation.y =
      Math.cos(t * speed + arm.phase) * movement * 0.5 +
      actionLift;
  });

  renderer.render(scene, camera);
}

// DIMENSIONI
function resize() {
  const width = container.clientWidth || 700;
  const height = container.clientHeight || 430;

  camera.aspect = width / height;
  camera.updateProjectionMatrix();

  renderer.setSize(width, height, false);
}

resize();

if (typeof ResizeObserver !== "undefined") {
  new ResizeObserver(resize).observe(container);
} else {
  window.addEventListener("resize", resize);
}

animate();

// COLLEGAMENTO ALLA DASHBOARD
window.octopus3D = {
  setSlotState,
  triggerBuy,
  detach,
  setRunning
};
