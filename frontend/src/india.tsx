import { createRoot } from "react-dom/client";
import "./styles.css";
import { IndiaLab } from "./features/markets/IndiaLab";

createRoot(document.getElementById("india-root")!).render(
  <main style={{maxWidth:1280,margin:"auto",padding:"clamp(12px,3vw,34px)"}}>
    <strong>HM Trading　/　India AI</strong>
    <IndiaLab />
  </main>
);
