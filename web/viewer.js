// PrintAble 3D viewer: a printer build plate with a millimetre grid, the model in
// filament teal, and its size labelled in mm. Loaded on demand by app.js.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';
import { CSS2DRenderer, CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';

const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

// Colors come from the page's design tokens so the viewer follows light and dark mode.
function token(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || '#888888';
}

function gridLines(size, spacing, color) {
  const half = size / 2;
  const points = [];
  for (let v = -half; v <= half + 1e-6; v += spacing) {
    points.push(-half, v, 0, half, v, 0, v, -half, 0, v, half, 0);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(points, 3));
  return new THREE.LineSegments(geometry, new THREE.LineBasicMaterial({ color }));
}

function fmt(mm) {
  return `${Math.round(mm * 10) / 10} mm`;
}

export class PlateViewer {
  constructor(stage, { plateSize = 200 } = {}) {
    this.stage = stage;
    this.plateSize = plateSize;
    this.mesh = null;
    this.size = null;

    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.domElement.className = 'viewer__canvas';
    this.renderer.domElement.setAttribute('role', 'img');
    this.renderer.domElement.setAttribute('aria-label', 'Empty 3D build plate');
    stage.append(this.renderer.domElement);

    this.labels = new CSS2DRenderer();
    this.labels.domElement.className = 'viewer__labels';
    stage.append(this.labels.domElement);

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(35, 1, 1, 5000);
    this.camera.up.set(0, 0, 1);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = false;
    this.controls.maxPolarAngle = Math.PI * 0.495; // stay above the plate
    this.controls.addEventListener('change', () => this.render());

    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x444444, 1.6));
    this.sun = new THREE.DirectionalLight(0xffffff, 1.6);
    this.sun.position.set(120, -160, 260);
    this.scene.add(this.sun);

    this.plate = new THREE.Group();
    this.scene.add(this.plate);
    this.dims = new THREE.Group();
    this.scene.add(this.dims);

    this.material = new THREE.MeshStandardMaterial({ roughness: 0.55, metalness: 0.05 });

    this.applyTheme();
    this.resize();
    this.resetView();

    this.resizeObserver = new ResizeObserver(() => this.resize());
    this.resizeObserver.observe(stage);
  }

  // Build plate: surface, 10 mm grid, 50 mm grid and a border
  buildPlate() {
    this.plate.clear();
    const size = this.plateSize;
    const surface = new THREE.Mesh(
      new THREE.PlaneGeometry(size, size),
      new THREE.MeshBasicMaterial({ color: token('--color-plate') }),
    );
    surface.position.z = -0.05;
    this.plate.add(surface);
    this.plate.add(gridLines(size, 10, token('--color-grid')));
    const major = gridLines(size, 50, token('--color-field'));
    major.position.z = 0.02;
    this.plate.add(major);
    const half = size / 2;
    const border = new THREE.LineLoop(
      new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(-half, -half, 0.03), new THREE.Vector3(half, -half, 0.03),
        new THREE.Vector3(half, half, 0.03), new THREE.Vector3(-half, half, 0.03),
      ]),
      new THREE.LineBasicMaterial({ color: token('--color-ink') }),
    );
    this.plate.add(border);
  }

  applyTheme() {
    this.scene.background = new THREE.Color(token('--color-surface'));
    this.material.color = new THREE.Color(token('--color-teal'));
    this.buildPlate();
    if (this.size) this.buildDimensions();
    this.render();
  }

  resize() {
    const { clientWidth: w, clientHeight: h } = this.stage;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.labels.setSize(w, h);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.render();
  }

  // Show a model from STL bytes. The model is centred on the plate and rests on it.
  load(buffer, description = 'Your tool') {
    const geometry = new STLLoader().parse(buffer);
    geometry.computeBoundingBox();
    const box = geometry.boundingBox;
    geometry.translate(-(box.min.x + box.max.x) / 2, -(box.min.y + box.max.y) / 2, -box.min.z);
    geometry.computeVertexNormals();
    geometry.computeBoundingBox();

    const firstModel = !this.mesh;
    if (this.mesh) {
      this.scene.remove(this.mesh);
      this.mesh.geometry.dispose();
    }
    this.mesh = new THREE.Mesh(geometry, this.material);
    this.scene.add(this.mesh);

    const size = new THREE.Vector3();
    geometry.boundingBox.getSize(size);
    this.size = size;
    this.buildDimensions();

    const [x, y, z] = [size.x, size.y, size.z].map((v) => Math.round(v * 10) / 10);
    this.renderer.domElement.setAttribute(
      'aria-label', `3D preview of ${description}, ${x} by ${y} by ${z} millimeters, on a 200 millimeter build plate.`,
    );

    if (firstModel) this.resetView();
    this.fadeIn();
    return { x, y, z };
  }

  // Size labels: a thin box around the model with each dimension written in mm
  buildDimensions() {
    this.dims.traverse((obj) => { if (obj.element) obj.element.remove(); });
    this.dims.clear();
    const { x, y, z } = this.size;
    const box = new THREE.LineSegments(
      new THREE.EdgesGeometry(new THREE.BoxGeometry(x, y, z)),
      new THREE.LineBasicMaterial({ color: token('--color-field'), transparent: true, opacity: 0.7 }),
    );
    box.position.set(0, 0, z / 2);
    this.dims.add(box);

    const label = (text, position) => {
      const el = document.createElement('span');
      el.className = 'viewer__dim';
      el.textContent = text;
      const obj = new CSS2DObject(el);
      obj.position.copy(position);
      this.dims.add(obj);
    };
    label(fmt(x), new THREE.Vector3(0, -y / 2 - 6, 0));
    label(fmt(y), new THREE.Vector3(x / 2 + 6, 0, 0));
    label(fmt(z), new THREE.Vector3(x / 2 + 4, -y / 2 - 4, z / 2));
  }

  // Regenerated models fade in; skipped when the person prefers reduced motion
  fadeIn() {
    const settle = () => {
      this.material.opacity = 1;
      this.material.transparent = false;
      this.material.needsUpdate = true;
      this.render();
    };
    if (reducedMotion.matches) {
      settle();
      return;
    }
    this.material.transparent = true;
    this.material.needsUpdate = true;
    const start = performance.now();
    const duration = 400;
    const step = (now) => {
      const t = Math.min(1, (now - start) / duration);
      this.material.opacity = 0.35 + 0.65 * t;
      this.render();
      if (t < 1) requestAnimationFrame(step);
      else settle();
    };
    requestAnimationFrame(step);
  }

  resetView() {
    const extent = this.size ? Math.max(this.size.x, this.size.y, this.size.z, 40) : this.plateSize;
    const height = this.size ? this.size.z / 2 : 0;
    const distance = extent * 2.4;
    this.controls.target.set(0, 0, height);
    this.camera.position.set(distance * 0.55, -distance * 0.8, height + distance * 0.6);
    this.controls.update();
    this.render();
  }

  turn(degrees) {
    const offset = this.camera.position.clone().sub(this.controls.target);
    offset.applyAxisAngle(new THREE.Vector3(0, 0, 1), THREE.MathUtils.degToRad(degrees));
    this.camera.position.copy(this.controls.target).add(offset);
    this.controls.update();
  }

  zoom(factor) {
    const offset = this.camera.position.clone().sub(this.controls.target).multiplyScalar(factor);
    const length = offset.length();
    if (length < 20 || length > 2000) return;
    this.camera.position.copy(this.controls.target).add(offset);
    this.controls.update();
  }

  render() {
    this.renderer.render(this.scene, this.camera);
    this.labels.render(this.scene, this.camera);
  }
}

// One shared offscreen renderer for Library thumbnails
let thumbRenderer = null;

export function renderThumbnail(buffer, width = 480, height = 360) {
  if (!thumbRenderer) {
    thumbRenderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  }
  thumbRenderer.setPixelRatio(1);
  thumbRenderer.setSize(width, height, false);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(token('--color-surface'));
  scene.add(new THREE.HemisphereLight(0xffffff, 0x444444, 1.6));
  const sun = new THREE.DirectionalLight(0xffffff, 1.6);
  sun.position.set(120, -160, 260);
  scene.add(sun);

  const geometry = new STLLoader().parse(buffer);
  geometry.computeBoundingBox();
  const box = geometry.boundingBox;
  geometry.translate(-(box.min.x + box.max.x) / 2, -(box.min.y + box.max.y) / 2, -box.min.z);
  geometry.computeVertexNormals();
  const size = new THREE.Vector3();
  box.getSize(size);
  scene.add(new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({
    color: token('--color-teal'), roughness: 0.55, metalness: 0.05,
  })));
  const extent = Math.max(size.x, size.y, size.z) * 1.4 + 20;
  scene.add(gridLines(Math.ceil(extent / 10) * 10, 10, token('--color-grid')));

  const camera = new THREE.PerspectiveCamera(35, width / height, 1, 5000);
  camera.up.set(0, 0, 1);
  const distance = Math.max(size.x, size.y, size.z) * 2.3;
  camera.position.set(distance * 0.55, -distance * 0.8, size.z / 2 + distance * 0.6);
  camera.lookAt(0, 0, size.z / 2);

  thumbRenderer.render(scene, camera);
  geometry.dispose();
  return thumbRenderer.domElement.toDataURL('image/png');
}
