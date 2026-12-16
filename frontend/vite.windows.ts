import { mergeConfig } from "vite";
import base from "./vite.config";
import { fileURLToPath } from "node:url";

// Shared dictionary UI for packaged Windows and Android versions.
export default mergeConfig(base, {
  resolve: {
    alias: [
      {
        find: "./Dictionary.vue",
        replacement: fileURLToPath(
          new URL("./src/WindowsDictionary.vue", import.meta.url),
        ),
      },
    ],
  },
});
