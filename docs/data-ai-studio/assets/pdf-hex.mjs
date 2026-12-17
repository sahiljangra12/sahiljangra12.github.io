if (typeof Uint8Array.prototype.toHex !== "function") {
  Object.defineProperty(Uint8Array.prototype, "toHex", {
    configurable: true, writable: true,
    value() { return Array.from(this, byte => byte.toString(16).padStart(2, "0")).join(""); }
  });
}
