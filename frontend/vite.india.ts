import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins:[react()],
  base:"/static/app/",
  build:{
    rollupOptions:{input:"india.html"},
    outDir:"../.scratch/india-standalone",
    emptyOutDir:true,
  },
});
