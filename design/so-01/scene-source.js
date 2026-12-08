import {
  ACESFilmicToneMapping, Box3, Color, Mesh, MeshBasicMaterial, OrthographicCamera,
  PlaneGeometry, PMREMGenerator, Scene, WebGLRenderer,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

// v2 model is authored in metres (design/so-01/measurements.json). The scene works in
// body-radius units so camera and scroll choreography stay independent of the final size.

function studio(renderer) {
  const room = new Scene();
  room.background = new Color(0x646760);
  const lights = [
    { position: [-3, 2, 4], width: .95, height: 6, energy: 5 },
    { position: [4, 2, 3], width: 2, height: 5, energy: 1.7 },
    { position: [0, 4, -3], width: 3, height: 2, energy: 3 },
  ];
  for (const { position, width, height, energy } of lights) {
    const light = new Mesh(new PlaneGeometry(width, height),
      new MeshBasicMaterial({ color: new Color(energy, energy, energy) }));
    light.position.set(...position);
    light.lookAt(0, 1.4, 0);
    room.add(light);
  }
  const generator = new PMREMGenerator(renderer);
  const environment = generator.fromScene(room, .025);
  generator.dispose();
  room.traverse(node => {
    node.geometry?.dispose();
    node.material?.dispose();
  });
  return environment;
}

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
    renderer.setPixelRatio(Math.min(devicePixelRatio, matchMedia('(pointer: coarse)').matches ? 1.25 : 1.5));
    renderer.toneMapping = ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1;
    const scene = new Scene();
    environment = studio(renderer);
    scene.environment = environment.texture;
    scene.environmentIntensity = 1.05;
    const gltf = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
      .loadAsync(new URL('./jar.glb', import.meta.url).href);
    model = gltf.scene;
    model.updateMatrixWorld(true);
    // Body radius in metres, read from the whole model (meshopt stores geometry quantised).
    const radius = new Box3().setFromObject(model, true).max.x;
    const unit = 1 / radius;
    model.scale.setScalar(unit);
    const jar = model.getObjectByName('Jar pivot') ?? model.getObjectByName('Jar_pivot');
    const cap = model.getObjectByName('Cap pivot') ?? model.getObjectByName('Cap_pivot');
    if (!jar || !cap) throw new Error('Jar or cap pivot missing from the source model');
    const capRest = cap.position.y;
    scene.add(model);
    const camera = new OrthographicCamera(-2, 2, 2, -2, .1, 30);
    camera.position.set(0, 2.95, 8.8);
    camera.lookAt(0, 1.58, 0);
    let width = 0;
    let height = 0;

    return {
      draw(angle, lift) {
        const bounds = canvas.parentElement.getBoundingClientRect();
        const nextWidth = Math.round(bounds.width);
        const nextHeight = Math.round(bounds.height);
        if (!nextWidth || !nextHeight) return;
        if (nextWidth !== width || nextHeight !== height) {
          width = nextWidth;
          height = nextHeight;
          const aspect = width / height;
          const halfHeight = Math.max(2.25, 1.30 / aspect);
          camera.left = -halfHeight * aspect;
          camera.right = halfHeight * aspect;
          camera.top = halfHeight;
          camera.bottom = -halfHeight;
          camera.updateProjectionMatrix();
          renderer.setSize(width, height, false);
        }
        jar.rotation.y = angle;
        cap.position.y = capRest + lift / unit;
        cap.position.x = lift * .30 / unit;
        cap.rotation.z = lift * -.19;
        renderer.render(scene, camera);
      },
      dispose,
    };
  } catch (error) {
    dispose();
    throw error;
  }
}
