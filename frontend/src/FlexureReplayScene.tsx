import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { stressColor, type FlexureReplay, type ReplayCase } from "./lib/flexureReplay";

interface Props {
  entry: ReplayCase;
  geometry: FlexureReplay["geometry"];
  deflection: number;
  ratio: number;
  limit: number;
  resetRevision: number;
  label: string;
  onUnavailable: () => void;
}

export default function FlexureReplayScene(props: Props) {
  const ref = useRef<HTMLCanvasElement>(null);
  const propsRef = useRef(props);
  const pose = useRef<((ratio: number) => void) | null>(null);
  const reset = useRef<(() => void) | null>(null);
  propsRef.current = props;
  const { entry, geometry, deflection, limit } = props;

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false });
    } catch {
      propsRef.current.onUnavailable();
      return;
    }
    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#101f27");
    const camera = new THREE.PerspectiveCamera(36, 1, 0.1, 1e5);
    camera.up.set(0, 0, 1);
    const controls = new OrbitControls(camera, canvas);
    controls.enablePan = false;

    const positions = new Float32Array(entry.points_mm.length * 3);
    const colors = new Float32Array(entry.points_mm.length * 3);
    const basePositions = new Float32Array(positions.length);
    const shift = new Float32Array(positions.length);
    const colorShift = new Float32Array(positions.length);
    const zeroColor = stressColor(0, limit);
    entry.points_mm.forEach((v, i) => basePositions.set(v, i * 3));
    entry.displacement_mm.forEach((v, i) => shift.set(v, i * 3));
    entry.axial_stress_mpa.forEach((value, i) => {
      const color = stressColor(value, limit);
      for (let c = 0; c < 3; c++) colorShift[3 * i + c] = color[c] - zeroColor[c];
    });
    const index = new Uint32Array(entry.surface_triangles.length * 3);
    entry.surface_triangles.forEach((v, i) => index.set(v, i * 3));
    positions.set(basePositions);
    const surface = new THREE.BufferGeometry();
    const position = new THREE.BufferAttribute(positions, 3).setUsage(THREE.DynamicDrawUsage);
    const color = new THREE.BufferAttribute(colors, 3).setUsage(THREE.DynamicDrawUsage);
    surface.setAttribute("position", position);
    surface.setAttribute("color", color);
    surface.setIndex(new THREE.BufferAttribute(index, 1));
    surface.computeBoundingBox();
    const bounds = surface.boundingBox!;
    const center = bounds.getCenter(new THREE.Vector3());
    const size = bounds.getSize(new THREE.Vector3()).length();
    const surfaceMaterial = new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide });
    const specimen = new THREE.Mesh(surface, surfaceMaterial);
    specimen.frustumCulled = false;
    scene.add(specimen);

    // Placeholder rollers, not a contact or machine model. Cylinder axes point across the bar.
    const radius = Math.max(geometry.depth_mm * 0.52, geometry.length_mm * 0.01);
    const roller = new THREE.CylinderGeometry(radius, radius, geometry.width_mm * 1.24, 24);
    const fixtureMaterial = new THREE.MeshStandardMaterial({ color: "#566a77", roughness: 0.72 });
    function fixture(x: number, z: number) {
      const item = new THREE.Mesh(roller, fixtureMaterial);
      item.position.set(x, center.y, z);
      scene.add(item);
      return item;
    }
    fixture(geometry.left_support_x_mm, bounds.min.z - radius);
    fixture(geometry.right_support_x_mm, bounds.min.z - radius);
    const noseHeight = bounds.max.z + radius;
    const nose = fixture(geometry.nose_x_mm, noseHeight);
    const ambient = new THREE.HemisphereLight("#ebf7ff", "#33454b", 2);
    ambient.position.set(0, 0, 1);
    const key = new THREE.DirectionalLight("#f0fbff", 2);
    key.position.set(center.x + 5, center.y - 20, center.z + 50);
    scene.add(ambient, key);

    function render() { renderer.render(scene, camera); }
    function resize() {
      if (!canvas) return;
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.7));
      renderer.setSize(rect.width, rect.height, false);
      camera.aspect = rect.width / rect.height;
      camera.updateProjectionMatrix();
      render();
    }

    controls.target.copy(center);
    // More frontal than the regular FEM view so deflection is visible without exaggeration.
    camera.position.copy(center).add(new THREE.Vector3(0.52, -1.9, 0.82).normalize().multiplyScalar(size * 1.55));
    controls.minDistance = size * 0.42;
    controls.maxDistance = size * 6;
    controls.update();
    controls.saveState();
    controls.addEventListener("change", render);
    reset.current = () => controls.reset();
    pose.current = (ratio) => {
      for (let i = 0; i < positions.length; i++) {
        positions[i] = basePositions[i] + shift[i] * ratio;
        colors[i] = zeroColor[i % 3] + colorShift[i] * ratio;
      }
      position.needsUpdate = true;
      color.needsUpdate = true;
      nose.position.z = noseHeight - deflection * ratio;
      render();
    };
    pose.current(propsRef.current.ratio);
    const observer = new ResizeObserver(resize);
    observer.observe(canvas);
    resize();
    const contextLost = (event: Event) => {
      event.preventDefault();
      propsRef.current.onUnavailable();
    };
    canvas.addEventListener("webglcontextlost", contextLost);
    return () => {
      canvas.removeEventListener("webglcontextlost", contextLost);
      observer.disconnect();
      controls.removeEventListener("change", render);
      controls.dispose();
      surface.dispose();
      surfaceMaterial.dispose();
      roller.dispose();
      fixtureMaterial.dispose();
      renderer.dispose();
      pose.current = null;
      reset.current = null;
    };
  }, [entry, geometry, deflection, limit]);

  useEffect(() => pose.current?.(props.ratio), [props.ratio]);
  useEffect(() => reset.current?.(), [props.resetRevision]);

  return <canvas className="flex-replay-canvas" ref={ref} aria-label={props.label + " deflected beam and placeholder fixture"} role="img" />;
}
