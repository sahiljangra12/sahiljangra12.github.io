// Profile preferences stay on this device, outside chat history and model context.
(() => {
  const key = "studio-profile-v1";
  const dialog = $("#profile"), form = $("#profile-form"), input = $("#profile-name");
  const profession = $("#profession"), opener = $("#profile-open"), title = $("#profile-title");
  const home = $(".greet"), original = home.textContent, note = $("#profile-note");
  const portraits = [
    ["Orbit", "#b7d4ff", "M19 7a7.8 7.8 0 1 1-14 7M5 10a7.8 7.8 0 0 1 11-5M7 9C-5 19 5 20 14 15S24 3 17 7"],
    ["Dawn", "#ffcea1", "M3 15h18M6 18h12M9 21h6M7 15a5 5 0 0 1 10 0M12 3v3m-7 0 2 2m10 0 2-2M2 10l2 1m16 0 2-1"],
    ["Peaks", "#ade5cc", "M2 18 10 5l8 13H2Zm11-8 3-4 6 12h-4M6 12l3-1 2 2 2-2"],
    ["Bloom", "#f8bcd1", "M12 7C7-1 2 6 7 10c-9 0-4 10 2 6-3 8 9 8 6 0 6 4 11-6 2-6 5-4 0-11-5-3ZM14 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z"],
    ["Nova", "#cfbfff", "M10 4q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9Zm8-2v6m-3-3h6"],
    ["Tide", "#9fe0f1", "M3 8q3-4 9 0t9 0M3 13q3-4 9 0t9 0M3 18q3-4 9 0t9 0"]
  ];
  function portrait(index) {
    const [name, color, path] = portraits[index] || ["Profile", "var(--wash)", "M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 20c0-8 16-8 16 0"];
    const circle = el("span", "portrait");
    circle.style.background = color;
    circle.title = name;
    const pic = svgEl("svg", {viewBox:"0 0 24 24", "aria-hidden":"true"});
    pic.append(svgEl("path", {d:path, fill:"none", stroke:portraits[index] ? "#202332" : "currentColor",
      "stroke-linejoin":"round", "stroke-linecap":"round", "stroke-width":"1.65"}));
    circle.append(pic);
    return circle;
  }
  portraits.forEach(([name], i) => {
    const label = el("label"), radio = el("input");
    radio.type = "radio"; radio.name = "avatar"; radio.value = String(i);
    radio.setAttribute("aria-label", name);
    label.append(radio, portrait(i));
    $("#portraits").append(label);
  });
  const clean = name => typeof name === "string" ? name.trim().replace(/\s+/g," ").slice(0,36) : "";
  let profile, editing;
  try { profile = JSON.parse(localStorage.getItem(key)); } catch {}
  function greet() {
    const hour = new Date().getHours();
    const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
    const name = clean(profile?.name);
    home.textContent = name ? greeting + ", " + name : original;
    title.textContent = editing ? "Your profile" : greeting;
  }
  function apply() {
    const avatar = Number.isInteger(profile?.avatar) ? profile.avatar : -1;
    opener.replaceChildren(portrait(avatar));
    opener.firstChild.removeAttribute("title");
    greet();
  }
  function openProfile(edit) {
    editing = edit;
    input.value = clean(profile?.name);
    input.setCustomValidity("");
    profession.value = profile?.profession || "";
    form.elements.avatar.value = String(portraits[profile?.avatar] ? profile.avatar : 0);
    $("#profile-clear").hidden = !clean(profile?.name);
    $("#profile-save").textContent = edit ? "Save" : "Get started";
    $("#profile-skip").textContent = edit ? "Cancel" : "Skip";
    greet();
    dialog.showModal();
  }
  function save(data) {
    profile = data;
    try { localStorage.setItem(key, JSON.stringify(data)); }
    catch { note.textContent = "Browser storage is unavailable. Changes last until you reload."; }
    apply();
    dialog.close();
  }
  opener.onclick = () => openProfile(true);
  $("#profile-skip").onclick = () => editing ? dialog.close() : save({});
  $("#profile-clear").onclick = () => save({});
  dialog.oncancel = event => { if (!editing) { event.preventDefault(); save({}); } };
  input.oninput = () => input.setCustomValidity("");
  form.onsubmit = event => {
    event.preventDefault();
    const name = clean(input.value);
    if (!name) { input.setCustomValidity("Enter a name or skip this step."); input.reportValidity(); return; }
    save({name, avatar:Number(form.elements.avatar.value), profession:profession.value});
  };
  apply();
  if (!profile) openProfile(false);
  window.addEventListener("pageshow", greet);
  document.addEventListener("visibilitychange", greet);
  setInterval(greet, 60000);
})();
