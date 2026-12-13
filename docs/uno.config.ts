import { defineConfig, presetWind4 } from 'unocss';

// Fumadocs supplies its own prebuilt reset and theme; avoid applying a second reset.
export default defineConfig({
  presets: [presetWind4({ preflights: { reset: false } })],
});
