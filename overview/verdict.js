// The sky's sentence: « All calm » only when nothing needs a gesture AND every source of « Needs you » was read.
export function verdict({needs, down, unread, reading, sources = 1}) {
  if (!sources && !needs && !down) return {say: "No data source configured", sub: "Add [overview.*] tables to config.toml (docs/instance.md)", weather: "cloudy"};
  const missing = unread.length ? `Could not read: ${unread.join(", ")}` : reading.length ? `Still reading: ${reading.join(", ")}` : "";
  const say = needs ? `${needs} thing${needs === 1 ? "" : "s"} need${needs === 1 ? "s" : ""} you`
    : unread.length ? "Cannot check everything" : reading.length ? "Checking…" : "All calm, nothing needs you";
  return {say, sub: missing, weather: down ? "storm" : needs || missing ? "cloudy" : "calm"};
}
