const shapes = {
  history: '<path d="M3 10a9 9 0 1 1 1 7M3 4v6h6M12 7v5l3 2"/>',
  batch:
    '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M7 8h10M7 12h5M7 16h4m3-1 1.5 1.5L19 13"/>',
  analysis:
    '<path d="M3 6a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3v9a3 3 0 0 1-3 3h-7l-5.5 3v-3A3 3 0 0 1 3 15Z"/><path d="M6 11h3l2-4 2.5 7 1.7-3H18"/>',
  library: '<path d="M3 6.5 12 2l9 4.5L12 11zM3 12l9 4.5 9-4.5M3 17.3l9 4.5 9-4.5"/>',
  review:
    '<rect x="4" y="4" width="16" height="18" rx="3"/><rect x="8" y="2" width="8" height="4" rx="1" fill="currentColor" fill-opacity=".13"/><path d="m8 13 3 3 5-6"/>',
  compare: '<path d="M3 3v18h18M8 16v-5m5 5V5m5 11V9"/>',
  sliders:
    '<path d="M4 5h10m4 0h2M4 12h2m4 0h10M4 19h8m4 0h4"/><circle cx="16" cy="5" r="2"/><circle cx="8" cy="12" r="2"/><circle cx="14" cy="19" r="2"/>',
  help: '<circle cx="12" cy="12" r="9.2"/><path d="M9 9a3 3 0 1 1 4.4 2.6c-.9.5-1.4 1-1.4 2.2M12 17h.01"/>',
  shield: '<path d="M12 2 4 5v6c0 5 3.7 9 8 11 4.3-2 8-6 8-11V5Z"/><path d="m8.7 11.7 2.3 2.4 4.5-4.8"/>',
  lock: '<rect x="4.5" y="10" width="15" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 5v2"/>',
  panel: '<rect x="2.5" y="4" width="19" height="16" rx="2.5"/><path d="M9 4v16"/>',
  menu: '<path d="M3 6h18M3 12h18M3 18h18"/>',
  right: '<path d="m9 6 6 6-6 6"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  arrow: '<path d="M20 12H4m6-6-6 6 6 6"/>',
  export: '<path d="M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
  upload: '<path d="M12 15V3m-5 5 5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
  plus: '<path d="M12 4v16M4 12h16"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  play: '<path d="M6.7 4.4a1 1 0 0 1 1.6-.8l12 7.6a1 1 0 0 1 0 1.6l-12 7.6a1 1 0 0 1-1.6-.8z"/>',
  pause: '<path d="M8 4v16m8-16v16" stroke-width="4"/>',
  check: '<path d="m4 12 5 5L20 6"/>',
  done: '<circle cx="12" cy="12" r="9.5"/><path d="m7.5 12 3 3 6-6"/>',
  eye: '<path d="M2 12s3.3-7 10-7 10 7 10 7-3.3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/>',
  hide: '<path d="m3 3 18 18M10 5.2c6.7-1 10 3.2 12 6.8a16 16 0 0 1-2.7 3.6M6 6.8A15 15 0 0 0 2 12s3 7 10 7q2.3 0 4.1-.75M9.8 10a3 3 0 0 0 4.2 4.2"/>',
  pen: '<path d="M4 16 16.5 3.5a2.8 2.8 0 0 1 4 4L8 20l-5 1zM14 6l4 4"/>',
  send: '<path d="M12 20V4m-7 7 7-7 7 7" stroke-width="2.4"/>',
  trace: '<path d="M2 12h5l3-9 4 18 3-9h5"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7h.01"/>',
  detail: '<path d="m12 2 9 5v10l-9 5-9-5V7Z M3.5 7.3l8.5 5 8.5-5M12 12.3v9.3M8 5l8.5 4.5"/>',
  clock: '<circle cx="12" cy="12" r="9.2"/><path d="M12 6v6l3 2"/>',
  search: '<circle cx="10.5" cy="10.5" r="7.2"/><path d="m16 16 5 5"/>',
  file: '<path d="M4 4a2 2 0 0 1 2-2h8l6 6v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2ZM14 2v6h6M8 12h8m-8 4h6"/>',
  reset: '<path d="M3 10a9 9 0 1 1 2 8M3 4v6h6"/>',
  print: '<path d="M6 9V3h12v6M6 18H3V9h18v9h-3"/><path d="M6 14h12v7H6zM17 12h1"/>',
  bin: '<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/>',
  monitor:
    '<rect x="2" y="4" width="20" height="14" rx="2"/><path d="M8 21h8m-4 0v-3M6 10h3l2-3 2 6 2-3h3"/>',
  tag: '<path d="M3 3h9l9 9-9 9-9-9z"/><circle cx="8" cy="8" r="1"/>',
  filter: '<path d="M3 6h18M6 12h12M9 18h6"/>',
};
function ic(n, size = 18) {
  return (
    '<svg aria-hidden="true" width="' +
    size +
    '" height="' +
    size +
    '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' +
    (shapes[n] || "") +
    "</svg>"
  );
}
const logo =
  '<svg viewBox="0 0 40 44" width="35" height="39" fill="none" aria-hidden="true"><path d="M20 1 38 8v12C38 30 29 39 20 43 11 39 2 30 2 20V8Z" fill="#547bff"/><path d="M20 1 38 8v12c0 10-9 19-18 23z" fill="#3865ed"/><path d="M6.8 21h7.1l4.5-9.4 5.4 18L27 21h6.2" stroke="white" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>';
