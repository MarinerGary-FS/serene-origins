import {
  ACESFilmicToneMapping, Box3, PerspectiveCamera, PMREMGenerator, Scene, SRGBColorSpace, Vector3, WebGLRenderer,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

// The v2 model is authored in metres (design/so-01/measurements.json). The canvas is drawn
// transparent over the site's paper background, framed like the existing product photography.
export async function createScene(canvas) {
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'low-power' });
  let model;
  let environment;
  const dispose = () => {
    const textures = new Set();
    model?.traverse(node => {
      node.geometry?.dispose();
      if (!node.material) return;
      for (const value of Object.values(node.material)) if (value?.isTexture) textures.add(value);
      node.material.dispose();
    });
    for (const texture of textures) texture.dispose();
    environment?.dispose();
    renderer.dispose();
  };

  try {
    renderer.setPixelRatio(Math.min(devicePixelRatio, matchMedia('(pointer: coarse)').matches ? 1.5 : 2));
    renderer.outputColorSpace = SRGBColorSpace;
    renderer.toneMapping = ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    const scene = new Scene();
    const generator = new PMREMGenerator(renderer);
    environment = generator.fromScene(new RoomEnvironment(), 0.035);
    generator.dispose();
    scene.environment = environment.texture;
    scene.environmentIntensity = 0.9;

    const gltf = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
      .loadAsync(new URL('./jar.glb', import.meta.url).href);
    model = gltf.scene;
    model.updateMatrixWorld(true);
    const box = new Box3().setFromObject(model, true);
    const size = box.getSize(new Vector3());
    const jar = model.getObjectByName('Jar pivot') ?? model.getObjectByName('Jar_pivot');
    const cap = model.getObjectByName('Cap pivot') ?? model.getObjectByName('Cap_pivot');
    if (!jar || !cap) throw new Error('Jar or cap pivot missing from the source model');
    const capRest = cap.position.y;
    scene.add(model);

    // A slightly high, long-lens view, like the studio shots on the live site.
    const camera = new PerspectiveCamera(22, 1, 0.01, 10);
    const target = new Vector3(0, size.y * 0.6, 0);
    const fit = (aspect) => {
      const vFov = camera.fov * Math.PI / 180;
      const needH = size.y * 1.42;
      const needW = size.x * 1.25;
      const distH = needH / 2 / Math.tan(vFov / 2);
      const distW = needW / 2 / Math.tan(vFov / 2) / aspect;
      const dist = Math.max(distH, distW);
      camera.position.set(0, target.y + dist * 0.17, dist);
      camera.lookAt(target);
    };
    let width = 0;
    let height = 0;

    return {
      draw(angle, lift = 0) {
        const bounds = canvas.getBoundingClientRect();
        const nextWidth = Math.round(bounds.width);
        const nextHeight = Math.round(bounds.height);
        if (!nextWidth || !nextHeight) return;
        if (nextWidth !== width || nextHeight !== height) {
          width = nextWidth;
          height = nextHeight;
          camera.aspect = width / height;
          camera.updateProjectionMatrix();
          fit(camera.aspect);
          renderer.setSize(width, height, false);
        }
        jar.rotation.y = angle;
        cap.position.y = capRest + lift * size.y * 0.2;
        cap.position.x = lift * size.x * 0.06;
        cap.rotation.z = lift * -0.16;
        renderer.render(scene, camera);
      },
      // Where the jar opening is on the canvas, as fractions of its width and height.
      mouth() {
        const v = new Vector3(0, capRest * 0.98, 0).project(camera);
        return { x: (v.x + 1) / 2, y: (1 - v.y) / 2 };
      },
      dispose,
    };
  } catch (error) {
    dispose();
    throw error;
  }
}
