// Some older mobile browsers lack Uint8Array.toHex, used for PDF fingerprints.
// Install the compatibility method only in this worker before PDF.js starts.
import "./pdf-hex.mjs";
export { WorkerMessageHandler } from "../vendor/pdf.worker.min.mjs";
