/* @ds-bundle: {"format":4,"namespace":"Setshine","components":[{"name":"AppShell"},{"name":"Sidebar"},{"name":"Button"},{"name":"IconButton"},{"name":"Icon"},{"name":"Mark"},{"name":"Input"},{"name":"Select"},{"name":"Switch"},{"name":"ModeSelector"},{"name":"Composer"},{"name":"Dialog"},{"name":"Popover"},{"name":"Tooltip"},{"name":"PermissionDialog"},{"name":"Toast"},{"name":"StatusIndicator"},{"name":"ProviderBadge"},{"name":"ModelSelector"},{"name":"VoiceOrb"},{"name":"AudioVisualizer"},{"name":"MessageBubble"},{"name":"StreamingMessage"},{"name":"ActivityTimeline"},{"name":"SettingsRow"},{"name":"Skeleton"},{"name":"EmptyState"},{"name":"ErrorState"}]} */
var __ss = (() => {
  var __create = Object.create;
  var __defProp = Object.defineProperty;
  var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
  var __getOwnPropNames = Object.getOwnPropertyNames;
  var __getProtoOf = Object.getPrototypeOf;
  var __hasOwnProp = Object.prototype.hasOwnProperty;
  var __commonJS = (cb, mod) => function __require() {
    return mod || (0, cb[__getOwnPropNames(cb)[0]])((mod = { exports: {} }).exports, mod), mod.exports;
  };
  var __export = (target, all) => {
    for (var name in all)
      __defProp(target, name, { get: all[name], enumerable: true });
  };
  var __copyProps = (to, from, except, desc) => {
    if (from && typeof from === "object" || typeof from === "function") {
      for (let key of __getOwnPropNames(from))
        if (!__hasOwnProp.call(to, key) && key !== except)
          __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
    }
    return to;
  };
  var __toESM = (mod, isNodeMode, target) => (target = mod != null ? __create(__getProtoOf(mod)) : {}, __copyProps(
    // If the importer is in node compatibility mode or this is not an ESM
    // file that has been converted to a CommonJS file using a Babel-
    // compatible transform (i.e. "__esModule" has not been set), then set
    // "default" to the CommonJS "module.exports" for node compatibility.
    isNodeMode || !mod || !mod.__esModule ? __defProp(target, "default", { value: mod, enumerable: true }) : target,
    mod
  ));
  var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

  // g:react
  var require_react = __commonJS({
    "g:react"(exports, module) {
      module.exports = window.React;
    }
  });

  // index.tsx
  var src_exports = {};
  __export(src_exports, {
    ActivityTimeline: () => ActivityTimeline,
    AppShell: () => AppShell,
    AudioVisualizer: () => AudioVisualizer,
    Button: () => Button,
    Composer: () => Composer,
    Dialog: () => Dialog,
    EmptyState: () => EmptyState,
    ErrorState: () => ErrorState,
    ICONS: () => ICONS,
    Icon: () => Icon,
    IconButton: () => IconButton,
    Input: () => Input,
    MODES: () => MODES,
    Mark: () => Mark,
    MessageBubble: () => MessageBubble,
    ModeSelector: () => ModeSelector,
    ModelSelector: () => ModelSelector,
    NAV: () => NAV,
    PROVIDERS: () => PROVIDERS,
    PermissionDialog: () => PermissionDialog,
    Popover: () => Popover,
    ProviderBadge: () => ProviderBadge,
    Select: () => Select,
    SettingsGroup: () => SettingsGroup,
    SettingsRow: () => SettingsRow,
    Sidebar: () => Sidebar,
    Skeleton: () => Skeleton,
    StatusIndicator: () => StatusIndicator,
    StreamingMessage: () => StreamingMessage,
    Switch: () => Switch,
    Toast: () => Toast,
    Tooltip: () => Tooltip,
    VoiceOrb: () => VoiceOrb
  });

  // icons.tsx
  var React = __toESM(require_react());
  var P = (d) => ({ d });
  var C = (x, y, r, fill = false) => ({ c: [x, y, r], fill });
  var R = (x, y, w, h, rx) => ({ r: [x, y, w, h, rx] });
  var ICONS = {
    "voice": [P("M4.5 10a3.5 3.5 0 0 1 7 0"), P("M1.75 10h12.5"), P("M4.75 12.75h6.5")],
    "mic": [R(5.5, 1.75, 5, 8, 2.5), P("M3.25 7.5a4.75 4.75 0 0 0 9.5 0"), P("M8 12.25v2")],
    "mic-off": [P("M10.5 6.5V4.25a2.5 2.5 0 0 0-4.9-.7"), P("M5.5 6.25v1a2.5 2.5 0 0 0 4.1 1.9"), P("M3.25 7.5a4.75 4.75 0 0 0 7.6 3.8"), P("M12.6 8.6c.1-.36.15-.73.15-1.1"), P("M8 12.25v2"), P("M2.25 2.25l11.5 11.5")],
    "stop": [R(4, 4, 8, 8, 1.75)],
    "pause": [P("M5.75 3.75v8.5"), P("M10.25 3.75v8.5")],
    "play": [P("M5 3.5v9l7.25-4.5z")],
    "send": [P("M8 13.25V2.75"), P("M3.75 7L8 2.75 12.25 7")],
    "plus": [P("M8 3v10"), P("M3 8h10")],
    "search": [C(7, 7, 4.25), P("M10.25 10.25l3.25 3.25")],
    "chevron-down": [P("M4 6l4 4 4-4")],
    "chevron-up": [P("M4 10l4-4 4 4")],
    "chevron-right": [P("M6 4l4 4-4 4")],
    "chevron-left": [P("M10 4L6 8l4 4")],
    "check": [P("M3 8.5l3.25 3.25L13 5")],
    "x": [P("M4 4l8 8"), P("M12 4l-8 8")],
    "copy": [R(5.5, 5.5, 8, 8, 1.75), P("M10.5 5.5V4.25c0-.97-.78-1.75-1.75-1.75h-4.5c-.97 0-1.75.78-1.75 1.75v4.5c0 .97.78 1.75 1.75 1.75H5.5")],
    "retry": [P("M13.25 8a5.25 5.25 0 1 1-1.54-3.71"), P("M13.25 2.5v3h-3")],
    "settings": [P("M2.5 4.5h6.25"), P("M12.75 4.5h.75"), P("M2.5 11.5h.75"), P("M7.25 11.5h6.25"), C(10.75, 4.5, 1.75), C(5.25, 11.5, 1.75)],
    "history": [C(8, 8, 5.75), P("M8 5v3.25l2.25 1.5")],
    "explore": [C(8, 8, 5.75), P("M10.5 5.5L9.1 9.1 5.5 10.5 6.9 6.9z")],
    "memory": [P("M8 2.25l5.75 3L8 8.25l-5.75-3z"), P("M2.25 8.25L8 11.25l5.75-3"), P("M2.25 11L8 14l5.75-3")],
    "automation": [P("M9.25 1.75L3.75 9h4.25l-1.25 5.25L12.25 7H8z")],
    "sidebar": [R(2, 2.75, 12, 10.5, 2), P("M6.25 2.75v10.5")],
    "cloud": [P("M4.6 12.75h6.9a3.1 3.1 0 0 0 .3-6.18 4.1 4.1 0 0 0-7.85 1.07 2.6 2.6 0 0 0 .65 5.11z")],
    "device": [R(3, 3.25, 10, 7.25, 1.25), P("M1.5 12.75h13")],
    "external": [P("M6.25 3.5h6.25v6.25"), P("M12.5 3.5L4 12")],
    "alert": [P("M8 2.25L14.25 13H1.75z"), P("M8 6.5v3"), P("M8 11.25v.01")],
    "info": [C(8, 8, 5.75), P("M8 7.25v4"), P("M8 4.85v.01")],
    "check-circle": [C(8, 8, 5.75), P("M5.5 8.25l1.75 1.75L10.5 6.5")],
    "x-circle": [C(8, 8, 5.75), P("M6 6l4 4"), P("M10 6l-4 4")],
    "trash": [P("M2.75 4.25h10.5"), P("M6.25 4.25V2.75h3.5v1.5"), P("M4.25 4.25l.65 9h6.2l.65-9")],
    "edit": [P("M10.25 2.75l3 3-7.5 7.5h-3v-3z"), P("M8.75 4.25l3 3")],
    "more": [C(3.75, 8, 0.9, true), C(8, 8, 0.9, true), C(12.25, 8, 0.9, true)],
    "speaker": [P("M2.5 6h2.25L8.5 3v10L4.75 10H2.5z"), P("M11 5.25a3.75 3.75 0 0 1 0 5.5")],
    "lock": [R(3.25, 7, 9.5, 6.75, 1.75), P("M5.25 7V5a2.75 2.75 0 0 1 5.5 0v2")],
    "activity": [P("M1.5 8h2.75l2-4.75 3.5 9.5 2-4.75h2.75")],
    "companion": [P("M3 3.25h10c.55 0 1 .45 1 1v6.25c0 .55-.45 1-1 1H7.25L4.25 14v-2.5H3c-.55 0-1-.45-1-1V4.25c0-.55.45-1 1-1z")],
    "deep": [C(8, 8, 5.75), C(8, 8, 2.75), C(8, 8, 0.75, true)],
    "tutor": [P("M2 3.5h4.25C7.2 3.5 8 4.3 8 5.25v8.5c0-.97-.78-1.75-1.75-1.75H2z"), P("M14 3.5H9.75C8.8 3.5 8 4.3 8 5.25v8.5c0-.97.78-1.75 1.75-1.75H14z")],
    "brainstorm": [P("M8 1.75v2.5"), P("M8 11.75v2.5"), P("M1.75 8h2.5"), P("M11.75 8h2.5"), P("M3.6 3.6l1.75 1.75"), P("M10.65 10.65l1.75 1.75"), P("M12.4 3.6l-1.75 1.75"), P("M5.35 10.65L3.6 12.4")],
    "technical": [P("M5.5 4.25L1.75 8l3.75 3.75"), P("M10.5 4.25L14.25 8l-3.75 3.75")],
    "keyboard": [R(1.75, 3.75, 12.5, 8.5, 1.75), P("M4.5 6.5h.01"), P("M7 6.5h.01"), P("M9.5 6.5h.01"), P("M12 6.5h-.5"), P("M5 9.5h6")]
  };
  function Icon({ name, size = 16, title, className, ...rest }) {
    const parts = ICONS[name] || [];
    return /* @__PURE__ */ React.createElement(
      "svg",
      {
        viewBox: "0 0 16 16",
        width: size,
        height: size,
        fill: "none",
        stroke: "currentColor",
        strokeWidth: 1.5,
        strokeLinecap: "round",
        strokeLinejoin: "round",
        className: ["ss-icon", className].filter(Boolean).join(" "),
        role: title ? "img" : void 0,
        "aria-hidden": title ? void 0 : true,
        "aria-label": title,
        focusable: "false",
        ...rest
      },
      parts.map(
        (p, i) => "d" in p ? /* @__PURE__ */ React.createElement("path", { key: i, d: p.d }) : "c" in p ? /* @__PURE__ */ React.createElement("circle", { key: i, cx: p.c[0], cy: p.c[1], r: p.c[2], fill: p.fill ? "currentColor" : "none", stroke: p.fill ? "none" : void 0 }) : /* @__PURE__ */ React.createElement("rect", { key: i, x: p.r[0], y: p.r[1], width: p.r[2], height: p.r[3], rx: p.r[4] })
      )
    );
  }
  function Mark({ size = 20, tone = "brand" }) {
    return /* @__PURE__ */ React.createElement("svg", { viewBox: "0 0 24 24", width: size, height: size, "aria-hidden": "true", className: "ss-mark ss-mark-" + tone }, /* @__PURE__ */ React.createElement("path", { className: "ss-mark-sun", d: "M5 14a7 7 0 0 1 14 0z" }), /* @__PURE__ */ React.createElement("rect", { className: "ss-mark-line", x: "2", y: "15.5", width: "20", height: "1.75", rx: "0.875" }), /* @__PURE__ */ React.createElement("rect", { className: "ss-mark-line ss-mark-r1", x: "6", y: "18.75", width: "12", height: "1.75", rx: "0.875" }), /* @__PURE__ */ React.createElement("rect", { className: "ss-mark-line ss-mark-r2", x: "9.5", y: "22", width: "5", height: "1.75", rx: "0.875" }));
  }

  // primitives.tsx
  var React2 = __toESM(require_react());
  var cx = (...c) => c.filter(Boolean).join(" ");
  function Button({ variant = "secondary", size = "md", icon, iconRight, loading, disabled, className, children, ...rest }) {
    return /* @__PURE__ */ React2.createElement(
      "button",
      {
        type: "button",
        ...rest,
        disabled: disabled || loading,
        "aria-busy": loading || void 0,
        className: cx("ss-btn", "ss-btn-" + variant, "ss-btn-" + size, loading && "is-loading", className)
      },
      loading && /* @__PURE__ */ React2.createElement("span", { className: "ss-spinner", "aria-hidden": "true" }),
      icon && /* @__PURE__ */ React2.createElement(Icon, { name: icon, size: size === "sm" ? 14 : 16 }),
      children != null && /* @__PURE__ */ React2.createElement("span", { className: "ss-btn-label" }, children),
      iconRight && /* @__PURE__ */ React2.createElement(Icon, { name: iconRight, size: 14 })
    );
  }
  var IconButton = React2.forwardRef(function IconButton2({ icon, label, variant = "ghost", size = "md", active, tooltip, shortcut, className, ...rest }, ref) {
    const btn = /* @__PURE__ */ React2.createElement(
      "button",
      {
        ref,
        type: "button",
        "aria-label": label,
        "aria-pressed": active === void 0 ? void 0 : active,
        ...rest,
        className: cx("ss-iconbtn", "ss-btn-" + variant, "ss-iconbtn-" + size, active && "is-active", className)
      },
      /* @__PURE__ */ React2.createElement(Icon, { name: icon, size: size === "sm" ? 14 : size === "lg" ? 18 : 16 })
    );
    return tooltip ? /* @__PURE__ */ React2.createElement(Tooltip, { content: label, shortcut }, btn) : btn;
  });
  function Input({ label, hint, error, icon, suffix, id, className, ...rest }) {
    const auto = React2.useId();
    const fid = id || auto;
    const hid = fid + "-hint";
    return /* @__PURE__ */ React2.createElement("div", { className: cx("ss-field", error && "is-invalid", className) }, label && /* @__PURE__ */ React2.createElement("label", { className: "ss-field-label", htmlFor: fid }, label), /* @__PURE__ */ React2.createElement("div", { className: "ss-input" }, icon && /* @__PURE__ */ React2.createElement(Icon, { name: icon }), /* @__PURE__ */ React2.createElement("input", { id: fid, "aria-invalid": error ? true : void 0, "aria-describedby": hint || error ? hid : void 0, ...rest }), suffix), (error || hint) && /* @__PURE__ */ React2.createElement("div", { id: hid, className: cx("ss-field-hint", error && "is-error") }, error && /* @__PURE__ */ React2.createElement(Icon, { name: "alert", size: 12 }), error || hint));
  }
  function Switch({ checked, onChange, label, disabled, id, hideLabel }) {
    return /* @__PURE__ */ React2.createElement(
      "button",
      {
        id,
        type: "button",
        role: "switch",
        "aria-checked": checked,
        "aria-label": hideLabel ? label : void 0,
        disabled,
        className: cx("ss-switch", checked && "is-on"),
        onClick: () => onChange(!checked)
      },
      /* @__PURE__ */ React2.createElement("span", { className: "ss-switch-track" }, /* @__PURE__ */ React2.createElement("span", { className: "ss-switch-thumb" })),
      !hideLabel && /* @__PURE__ */ React2.createElement("span", { className: "ss-switch-label" }, label)
    );
  }
  function useDismiss(open, refs, onDismiss) {
    React2.useEffect(() => {
      if (!open) return;
      const down = (e) => {
        if (!refs.some((r) => r.current && r.current.contains(e.target))) onDismiss();
      };
      const key = (e) => {
        if (e.key === "Escape") {
          e.stopPropagation();
          onDismiss();
        }
      };
      document.addEventListener("mousedown", down);
      document.addEventListener("keydown", key);
      return () => {
        document.removeEventListener("mousedown", down);
        document.removeEventListener("keydown", key);
      };
    }, [open]);
  }
  function Select({ label, value, options, onChange, placeholder = "Choose…", disabled, id, width, hideLabel }) {
    const auto = React2.useId();
    const fid = id || auto;
    const [open, setOpen] = React2.useState(false);
    const [hi, setHi] = React2.useState(0);
    const btn = React2.useRef(null);
    const list = React2.useRef(null);
    const current = options.find((o) => o.value === value);
    const close = () => {
      var _a;
      setOpen(false);
      (_a = btn.current) == null ? void 0 : _a.focus();
    };
    useDismiss(open, [btn, list], () => setOpen(false));
    React2.useEffect(() => {
      var _a;
      if (open) {
        setHi(Math.max(0, options.findIndex((o) => o.value === value)));
        (_a = list.current) == null ? void 0 : _a.focus();
      }
    }, [open]);
    const move = (d) => {
      let i = hi;
      for (let n = 0; n < options.length; n++) {
        i = (i + d + options.length) % options.length;
        if (!options[i].disabled) break;
      }
      setHi(i);
    };
    const onKey = (e) => {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        move(1);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        move(-1);
      } else if (e.key === "Home") {
        e.preventDefault();
        setHi(0);
      } else if (e.key === "End") {
        e.preventDefault();
        setHi(options.length - 1);
      } else if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        const o = options[hi];
        if (o && !o.disabled) {
          onChange(o.value);
          close();
        }
      } else if (e.key === "Escape") {
        e.preventDefault();
        close();
      } else if (e.key === "Tab") setOpen(false);
    };
    return /* @__PURE__ */ React2.createElement("div", { className: "ss-field ss-select", style: { width } }, label && /* @__PURE__ */ React2.createElement("label", { className: cx("ss-field-label", hideLabel && "ss-sr"), id: fid + "-l", htmlFor: fid }, label), /* @__PURE__ */ React2.createElement(
      "button",
      {
        ref: btn,
        id: fid,
        type: "button",
        className: "ss-select-trigger",
        disabled,
        "aria-haspopup": "listbox",
        "aria-expanded": open,
        "aria-labelledby": label ? fid + "-l " + fid : void 0,
        onClick: () => setOpen((o) => !o),
        onKeyDown: (e) => {
          if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            setOpen(true);
          }
        }
      },
      (current == null ? void 0 : current.icon) && /* @__PURE__ */ React2.createElement(Icon, { name: current.icon }),
      /* @__PURE__ */ React2.createElement("span", { className: cx("ss-select-value", !current && "is-placeholder") }, current ? current.label : placeholder),
      /* @__PURE__ */ React2.createElement(Icon, { name: "chevron-down", size: 14 })
    ), open && /* @__PURE__ */ React2.createElement(
      "ul",
      {
        ref: list,
        role: "listbox",
        tabIndex: -1,
        className: "ss-menu ss-select-menu",
        "aria-labelledby": label ? fid + "-l" : void 0,
        "aria-activedescendant": fid + "-o" + hi,
        onKeyDown: onKey
      },
      options.map((o, i) => /* @__PURE__ */ React2.createElement(
        "li",
        {
          key: o.value,
          id: fid + "-o" + i,
          role: "option",
          "aria-selected": o.value === value,
          "aria-disabled": o.disabled || void 0,
          className: cx("ss-menu-item", i === hi && "is-highlighted"),
          onMouseEnter: () => setHi(i),
          onClick: () => {
            if (!o.disabled) {
              onChange(o.value);
              close();
            }
          }
        },
        o.icon && /* @__PURE__ */ React2.createElement(Icon, { name: o.icon }),
        /* @__PURE__ */ React2.createElement("span", { className: "ss-menu-text" }, /* @__PURE__ */ React2.createElement("span", null, o.label), o.description && /* @__PURE__ */ React2.createElement("span", { className: "ss-menu-desc" }, o.description)),
        o.value === value && /* @__PURE__ */ React2.createElement(Icon, { name: "check", size: 14, className: "ss-menu-check" })
      ))
    ));
  }
  function Tooltip({ content, shortcut, side = "top", children, open: forced }) {
    const [open, setOpen] = React2.useState(false);
    const t = React2.useRef();
    const id = React2.useId();
    const show = (delay) => {
      window.clearTimeout(t.current);
      t.current = window.setTimeout(() => setOpen(true), delay);
    };
    const hide = () => {
      window.clearTimeout(t.current);
      setOpen(false);
    };
    React2.useEffect(() => () => window.clearTimeout(t.current), []);
    const visible = forced != null ? forced : open;
    return /* @__PURE__ */ React2.createElement(
      "span",
      {
        className: "ss-tip-anchor",
        onMouseEnter: () => show(450),
        onMouseLeave: hide,
        onFocus: () => show(0),
        onBlur: hide,
        onKeyDown: (e) => {
          if (e.key === "Escape") hide();
        }
      },
      React2.cloneElement(children, { "aria-describedby": visible ? id : void 0 }),
      visible && /* @__PURE__ */ React2.createElement("span", { role: "tooltip", id, className: cx("ss-tip", "ss-tip-" + side) }, content, shortcut && /* @__PURE__ */ React2.createElement("kbd", { className: "ss-kbd" }, shortcut))
    );
  }
  function Popover({ trigger, children, align = "start", side = "bottom", label, open: ctrl, onOpenChange, width }) {
    const [inner, setInner] = React2.useState(false);
    const open = ctrl != null ? ctrl : inner;
    const set = (v) => {
      if (ctrl === void 0) setInner(v);
      onOpenChange == null ? void 0 : onOpenChange(v);
    };
    const wrap = React2.useRef(null);
    const panel = React2.useRef(null);
    const close = () => {
      var _a, _b;
      set(false);
      (_b = (_a = wrap.current) == null ? void 0 : _a.querySelector("[aria-haspopup]")) == null ? void 0 : _b.focus();
    };
    useDismiss(open, [wrap], close);
    React2.useEffect(() => {
      var _a, _b;
      if (open) (_b = (_a = panel.current) == null ? void 0 : _a.querySelector('[data-autofocus], button:not([disabled]), [href], input, [tabindex="0"]')) == null ? void 0 : _b.focus();
    }, [open]);
    return /* @__PURE__ */ React2.createElement("span", { ref: wrap, className: "ss-pop-anchor" }, React2.cloneElement(trigger, { onClick: () => set(!open), "aria-expanded": open, "aria-haspopup": "dialog" }), open && /* @__PURE__ */ React2.createElement("div", { ref: panel, role: "dialog", "aria-label": label, className: cx("ss-pop", "ss-pop-" + align, "ss-pop-" + side), style: { width } }, typeof children === "function" ? children(close) : children));
  }
  var STATUS_TEXT = {
    available: "Available",
    connecting: "Connecting…",
    loading: "Loading…",
    "not-installed": "Not installed",
    "not-configured": "Not configured",
    unavailable: "Unavailable",
    error: "Error"
  };
  function StatusIndicator({ status, label, compact }) {
    const text = label || STATUS_TEXT[status];
    return /* @__PURE__ */ React2.createElement("span", { className: cx("ss-status", "ss-status-" + status), role: "status", "aria-label": compact ? text : void 0 }, /* @__PURE__ */ React2.createElement("span", { className: "ss-status-dot", "aria-hidden": "true" }), !compact && /* @__PURE__ */ React2.createElement("span", { className: "ss-status-text" }, text));
  }
  function Skeleton({ variant = "text", lines = 3, width, height, label = "Loading" }) {
    if (variant === "text")
      return /* @__PURE__ */ React2.createElement("div", { className: "ss-skel-lines", role: "status", "aria-label": label, style: { width } }, Array.from({ length: lines }, (_, i) => /* @__PURE__ */ React2.createElement("span", { key: i, className: "ss-skel", style: { width: i === lines - 1 && lines > 1 ? "62%" : "100%" } })));
    return /* @__PURE__ */ React2.createElement("span", { role: "status", "aria-label": label, className: cx("ss-skel", variant === "circle" && "ss-skel-circle"), style: { width: width != null ? width : variant === "circle" ? 32 : "100%", height: height != null ? height : variant === "circle" ? 32 : 64 } });
  }
  function EmptyState({ icon = "voice", title, description, action }) {
    return /* @__PURE__ */ React2.createElement("div", { className: "ss-empty" }, /* @__PURE__ */ React2.createElement("span", { className: "ss-empty-icon" }, /* @__PURE__ */ React2.createElement(Icon, { name: icon, size: 20 })), /* @__PURE__ */ React2.createElement("h3", { className: "ss-empty-title" }, title), description && /* @__PURE__ */ React2.createElement("p", { className: "ss-empty-desc" }, description), action && /* @__PURE__ */ React2.createElement("div", { className: "ss-empty-action" }, action));
  }
  function ErrorState({ title, description, action, secondaryAction, code, layout = "panel" }) {
    return /* @__PURE__ */ React2.createElement("div", { className: cx("ss-error", "ss-error-" + layout), role: "alert" }, /* @__PURE__ */ React2.createElement("span", { className: "ss-error-icon" }, /* @__PURE__ */ React2.createElement(Icon, { name: "alert", size: layout === "panel" ? 20 : 16 })), /* @__PURE__ */ React2.createElement("div", { className: "ss-error-body" }, /* @__PURE__ */ React2.createElement("div", { className: "ss-error-title" }, title), description && /* @__PURE__ */ React2.createElement("div", { className: "ss-error-desc" }, description), code && /* @__PURE__ */ React2.createElement("code", { className: "ss-error-code" }, code), (action || secondaryAction) && /* @__PURE__ */ React2.createElement("div", { className: "ss-error-actions" }, action, secondaryAction)));
  }
  var TOAST_ICON = { neutral: "info", info: "info", success: "check-circle", warning: "alert", danger: "x-circle" };
  function Toast({ tone = "neutral", title, description, action, onDismiss }) {
    return /* @__PURE__ */ React2.createElement("div", { className: cx("ss-toast", "ss-toast-" + tone), role: tone === "danger" ? "alert" : "status" }, /* @__PURE__ */ React2.createElement("span", { className: "ss-toast-icon" }, /* @__PURE__ */ React2.createElement(Icon, { name: TOAST_ICON[tone] })), /* @__PURE__ */ React2.createElement("div", { className: "ss-toast-body" }, /* @__PURE__ */ React2.createElement("div", { className: "ss-toast-title" }, title), description && /* @__PURE__ */ React2.createElement("div", { className: "ss-toast-desc" }, description)), action, onDismiss && /* @__PURE__ */ React2.createElement(IconButton, { icon: "x", label: "Dismiss", size: "sm", onClick: onDismiss }));
  }
  function Dialog({ open, onClose, title, description, children, footer, size = "md", busy, inline, icon, tone = "neutral" }) {
    const ref = React2.useRef(null);
    const id = React2.useId();
    React2.useEffect(() => {
      var _a, _b;
      if (!open || inline) return;
      const prev = document.activeElement;
      const first = ((_a = ref.current) == null ? void 0 : _a.querySelector("[data-autofocus]")) || ((_b = ref.current) == null ? void 0 : _b.querySelector('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'));
      first == null ? void 0 : first.focus();
      return () => prev == null ? void 0 : prev.focus();
    }, [open]);
    if (!open) return null;
    const onKey = (e) => {
      if (e.key === "Escape" && !busy) {
        e.stopPropagation();
        onClose();
      }
      if (e.key === "Tab" && ref.current) {
        const f = Array.from(ref.current.querySelectorAll('button:not([disabled]), [href], input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])'));
        if (!f.length) return;
        const a = f[0], z = f[f.length - 1];
        if (e.shiftKey && document.activeElement === a) {
          e.preventDefault();
          z.focus();
        } else if (!e.shiftKey && document.activeElement === z) {
          e.preventDefault();
          a.focus();
        }
      }
    };
    const box = /* @__PURE__ */ React2.createElement(
      "div",
      {
        ref,
        role: "dialog",
        "aria-modal": !inline,
        "aria-labelledby": id + "-t",
        "aria-describedby": description ? id + "-d" : void 0,
        className: cx("ss-dialog", "ss-dialog-" + size),
        onKeyDown: onKey
      },
      /* @__PURE__ */ React2.createElement("div", { className: "ss-dialog-head" }, icon && /* @__PURE__ */ React2.createElement("span", { className: cx("ss-dialog-icon", "ss-tone-" + tone) }, /* @__PURE__ */ React2.createElement(Icon, { name: icon, size: 18 })), /* @__PURE__ */ React2.createElement("div", { className: "ss-dialog-titles" }, /* @__PURE__ */ React2.createElement("h2", { className: "ss-dialog-title", id: id + "-t" }, title), description && /* @__PURE__ */ React2.createElement("p", { className: "ss-dialog-desc", id: id + "-d" }, description)), !busy && /* @__PURE__ */ React2.createElement(IconButton, { icon: "x", label: "Close", size: "sm", onClick: onClose, className: "ss-dialog-x" })),
      children && /* @__PURE__ */ React2.createElement("div", { className: "ss-dialog-body" }, children),
      footer && /* @__PURE__ */ React2.createElement("div", { className: "ss-dialog-foot" }, footer)
    );
    if (inline) return /* @__PURE__ */ React2.createElement("div", { className: "ss-dialog-inline" }, box);
    return /* @__PURE__ */ React2.createElement("div", { className: "ss-scrim", onMouseDown: (e) => {
      if (e.target === e.currentTarget && !busy) onClose();
    } }, box);
  }

  // voice.tsx
  var React3 = __toESM(require_react());
  var ORB_LABEL = {
    idle: "Ready",
    listening: "Listening",
    transcribing: "Transcribing",
    thinking: "Thinking",
    speaking: "Speaking",
    interrupted: "Interrupted",
    error: "Voice unavailable"
  };
  function VoiceOrb({ state, level, size = 168, onClick }) {
    const lv = typeof level === "number" && isFinite(level) ? Math.max(0, Math.min(1, level)) : 0;
    const live = (state === "listening" || state === "speaking") && typeof level === "number";
    const style = { "--ss-orb": size + "px", "--ss-level": live ? lv.toFixed(3) : "0" };
    const Tag = onClick ? "button" : "div";
    return /* @__PURE__ */ React3.createElement(
      Tag,
      {
        className: cx("ss-orb", "ss-orb-" + state, live && "is-live"),
        style,
        role: onClick ? void 0 : "img",
        type: onClick ? "button" : void 0,
        "aria-label": "Setshine voice: " + ORB_LABEL[state],
        onClick
      },
      /* @__PURE__ */ React3.createElement("span", { className: "ss-orb-halo" }),
      /* @__PURE__ */ React3.createElement("span", { className: "ss-orb-sky" }, /* @__PURE__ */ React3.createElement("span", { className: "ss-orb-sun" }, /* @__PURE__ */ React3.createElement("span", { className: "ss-orb-sheen" }))),
      /* @__PURE__ */ React3.createElement("span", { className: "ss-orb-horizon" }),
      /* @__PURE__ */ React3.createElement("span", { className: "ss-orb-water" }, /* @__PURE__ */ React3.createElement("span", { className: "ss-orb-ripple", style: { "--i": 0 } }), /* @__PURE__ */ React3.createElement("span", { className: "ss-orb-ripple", style: { "--i": 1 } }), /* @__PURE__ */ React3.createElement("span", { className: "ss-orb-ripple", style: { "--i": 2 } }), /* @__PURE__ */ React3.createElement("span", { className: "ss-orb-ripple", style: { "--i": 3 } }))
    );
  }
  function AudioVisualizer({ levels = [], bars = 32, source = "mic", paused, height = 32, label }) {
    const data = levels.slice(-bars);
    const pad = bars - data.length;
    return /* @__PURE__ */ React3.createElement(
      "div",
      {
        className: cx("ss-viz", "ss-viz-" + source, paused && "is-paused", !levels.length && "is-empty"),
        style: { height },
        role: label ? "img" : void 0,
        "aria-label": label,
        "aria-hidden": label ? void 0 : true
      },
      Array.from({ length: bars }, (_, i) => {
        const v = i < pad ? 0 : Math.max(0, Math.min(1, data[i - pad] || 0));
        return /* @__PURE__ */ React3.createElement("span", { key: i, className: "ss-viz-bar", style: { height: Math.max(2, v * height) } });
      })
    );
  }

  // conversation.tsx
  var React4 = __toESM(require_react());
  function MessageBubble({ role, children, time, spoken, copyText, onRetry, failed }) {
    const [copied, setCopied] = React4.useState(false);
    const copy = async () => {
      if (!copyText) return;
      try {
        await navigator.clipboard.writeText(copyText);
        setCopied(true);
        window.setTimeout(() => setCopied(false), 1600);
      } catch {
      }
    };
    if (role === "user")
      return /* @__PURE__ */ React4.createElement("div", { className: cx("ss-msg", "ss-msg-user", failed && "is-failed") }, /* @__PURE__ */ React4.createElement("div", { className: "ss-msg-bubble" }, children), (time || failed) && /* @__PURE__ */ React4.createElement("div", { className: "ss-msg-meta" }, spoken && /* @__PURE__ */ React4.createElement(Icon, { name: "mic", size: 12, title: "Spoken" }), failed ? /* @__PURE__ */ React4.createElement(React4.Fragment, null, /* @__PURE__ */ React4.createElement(Icon, { name: "alert", size: 12 }), /* @__PURE__ */ React4.createElement("span", null, "Not sent"), onRetry && /* @__PURE__ */ React4.createElement("button", { type: "button", className: "ss-link", onClick: onRetry }, "Retry")) : /* @__PURE__ */ React4.createElement("time", null, time)));
    return /* @__PURE__ */ React4.createElement("div", { className: "ss-msg ss-msg-assistant" }, /* @__PURE__ */ React4.createElement("div", { className: "ss-msg-text" }, children), /* @__PURE__ */ React4.createElement("div", { className: "ss-msg-actions" }, copyText && /* @__PURE__ */ React4.createElement(Tooltip, { content: copied ? "Copied" : "Copy" }, /* @__PURE__ */ React4.createElement(IconButton, { icon: copied ? "check" : "copy", label: copied ? "Copied" : "Copy response", size: "sm", onClick: copy })), onRetry && /* @__PURE__ */ React4.createElement(Tooltip, { content: "Retry" }, /* @__PURE__ */ React4.createElement(IconButton, { icon: "retry", label: "Retry response", size: "sm", onClick: onRetry })), time && /* @__PURE__ */ React4.createElement("time", { className: "ss-msg-time" }, time)));
  }
  function StreamingMessage({ text, state, onStop, speaking }) {
    return /* @__PURE__ */ React4.createElement("div", { className: cx("ss-msg", "ss-msg-assistant", "ss-stream", "is-" + state), "aria-live": state === "streaming" ? "polite" : void 0, "aria-busy": state === "streaming" }, /* @__PURE__ */ React4.createElement("div", { className: "ss-msg-text" }, text, state === "streaming" && /* @__PURE__ */ React4.createElement("span", { className: "ss-caret", "aria-hidden": "true" })), state === "streaming" && onStop && /* @__PURE__ */ React4.createElement("div", { className: "ss-msg-actions is-visible" }, /* @__PURE__ */ React4.createElement(Button, { size: "sm", variant: "secondary", icon: "stop", onClick: onStop }, speaking ? "Stop speaking" : "Stop"), speaking && /* @__PURE__ */ React4.createElement("span", { className: "ss-stream-note" }, /* @__PURE__ */ React4.createElement(Icon, { name: "speaker", size: 12 }), "Speaking · say anything to interrupt")), (state === "stopped" || state === "interrupted") && /* @__PURE__ */ React4.createElement("div", { className: "ss-stream-cut" }, /* @__PURE__ */ React4.createElement(Icon, { name: state === "interrupted" ? "mic" : "stop", size: 12 }), state === "interrupted" ? "Interrupted — you started speaking" : "Stopped"));
  }
  var ACT = {
    proposed: { icon: "automation", word: "Proposed" },
    awaiting: { icon: "alert", word: "Waiting for you" },
    running: { icon: "activity", word: "Running" },
    succeeded: { icon: "check", word: "Done" },
    failed: { icon: "x", word: "Failed" },
    declined: { icon: "x", word: "You declined" }
  };
  function ActivityTimeline({ items, onReview, compact }) {
    return /* @__PURE__ */ React4.createElement("ol", { className: cx("ss-timeline", compact && "is-compact"), "aria-label": "Tool activity" }, items.map((it) => /* @__PURE__ */ React4.createElement("li", { key: it.id, className: cx("ss-tl-item", "is-" + it.status) }, /* @__PURE__ */ React4.createElement("span", { className: "ss-tl-node", "aria-hidden": "true" }, it.status === "running" ? /* @__PURE__ */ React4.createElement("span", { className: "ss-spinner" }) : /* @__PURE__ */ React4.createElement(Icon, { name: ACT[it.status].icon, size: 12 })), /* @__PURE__ */ React4.createElement("div", { className: "ss-tl-body" }, /* @__PURE__ */ React4.createElement("div", { className: "ss-tl-line" }, /* @__PURE__ */ React4.createElement("span", { className: "ss-tl-action" }, it.action), it.target && /* @__PURE__ */ React4.createElement("span", { className: "ss-tl-target" }, it.target)), /* @__PURE__ */ React4.createElement("div", { className: "ss-tl-meta" }, /* @__PURE__ */ React4.createElement("span", { className: "ss-tl-word" }, ACT[it.status].word), it.time && /* @__PURE__ */ React4.createElement(React4.Fragment, null, /* @__PURE__ */ React4.createElement("span", { "aria-hidden": "true" }, "·"), /* @__PURE__ */ React4.createElement("time", null, it.time)), it.detail && /* @__PURE__ */ React4.createElement(React4.Fragment, null, /* @__PURE__ */ React4.createElement("span", { "aria-hidden": "true" }, "·"), /* @__PURE__ */ React4.createElement("span", null, it.detail)))), it.status === "awaiting" && onReview && /* @__PURE__ */ React4.createElement(Button, { size: "sm", variant: "secondary", onClick: () => onReview(it.id) }, "Review"))));
  }
  var MODES = [
    { id: "companion", label: "Companion", icon: "companion", description: "Easy back-and-forth. Short answers, follows your lead." },
    { id: "deep", label: "Deep Thinking", icon: "deep", description: "Slower and more thorough. Weighs trade-offs before answering." },
    { id: "tutor", label: "Tutor", icon: "tutor", description: "Teaches step by step and checks what you understood." },
    { id: "brainstorm", label: "Brainstorming", icon: "brainstorm", description: "Many ideas, quickly. Builds on yours instead of judging them." },
    { id: "technical", label: "Technical", icon: "technical", description: "Precise and code-first. Assumes you know the basics." }
  ];
  function ModeSelector({ value, onChange, modes = MODES, compact, hideDescription }) {
    const refs = React4.useRef([]);
    const idx = Math.max(0, modes.findIndex((m) => m.id === value));
    const current = modes[idx];
    const onKey = (e, i) => {
      var _a;
      const d = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
      if (!d) return;
      e.preventDefault();
      const n = (i + d + modes.length) % modes.length;
      onChange(modes[n].id);
      (_a = refs.current[n]) == null ? void 0 : _a.focus();
    };
    const descId = React4.useId();
    return /* @__PURE__ */ React4.createElement("div", { className: "ss-modes" }, /* @__PURE__ */ React4.createElement("div", { role: "radiogroup", "aria-label": "Conversation mode", "aria-describedby": hideDescription ? void 0 : descId, className: cx("ss-modes-row", compact && "is-compact") }, modes.map((m, i) => {
      const pill = /* @__PURE__ */ React4.createElement(
        "button",
        {
          key: m.id,
          ref: (el) => {
            refs.current[i] = el;
          },
          type: "button",
          role: "radio",
          "aria-checked": m.id === current.id,
          "aria-label": compact ? m.label : void 0,
          tabIndex: m.id === current.id ? 0 : -1,
          className: cx("ss-mode", m.id === current.id && "is-selected"),
          onClick: () => onChange(m.id),
          onKeyDown: (e) => onKey(e, i)
        },
        /* @__PURE__ */ React4.createElement(Icon, { name: m.icon, size: 14 }),
        !compact && /* @__PURE__ */ React4.createElement("span", null, m.label)
      );
      return compact ? /* @__PURE__ */ React4.createElement(Tooltip, { key: m.id, content: m.label }, pill) : pill;
    })), !hideDescription && /* @__PURE__ */ React4.createElement("p", { id: descId, className: "ss-modes-desc" }, current.description, " ", /* @__PURE__ */ React4.createElement("span", { className: "ss-modes-note" }, "Modes shape how Setshine responds — the model stays the same.")));
  }
  function Composer({ value, onChange, onSubmit, mic = "off", onMicToggle, busy, onStop, placeholder = "Message Setshine…", disabled, toolbar }) {
    const ta = React4.useRef(null);
    React4.useLayoutEffect(() => {
      const el = ta.current;
      if (!el) return;
      el.style.height = "auto";
      el.style.height = Math.min(el.scrollHeight, 180) + "px";
    }, [value]);
    const send = () => {
      const v = value.trim();
      if (v && !busy && !disabled) onSubmit(v);
    };
    const micLabel = mic === "listening" ? "Stop listening" : mic === "muted" ? "Unmute microphone" : mic === "unavailable" ? "Microphone unavailable" : "Start listening";
    return /* @__PURE__ */ React4.createElement("div", { className: cx("ss-composer", disabled && "is-disabled") }, /* @__PURE__ */ React4.createElement(
      "textarea",
      {
        ref: ta,
        rows: 1,
        value,
        placeholder,
        disabled,
        "aria-label": "Message",
        onChange: (e) => onChange(e.target.value),
        onKeyDown: (e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            send();
          }
        }
      }
    ), /* @__PURE__ */ React4.createElement("div", { className: "ss-composer-bar" }, /* @__PURE__ */ React4.createElement("div", { className: "ss-composer-tools" }, toolbar), /* @__PURE__ */ React4.createElement("div", { className: "ss-composer-actions" }, onMicToggle && /* @__PURE__ */ React4.createElement(
      IconButton,
      {
        icon: mic === "muted" || mic === "unavailable" ? "mic-off" : "mic",
        label: micLabel,
        tooltip: true,
        shortcut: "⌥Space",
        active: mic === "listening",
        disabled: mic === "unavailable",
        onClick: onMicToggle,
        className: cx("ss-composer-mic", "is-" + mic)
      }
    ), busy ? /* @__PURE__ */ React4.createElement(IconButton, { icon: "stop", label: "Stop generating", variant: "secondary", size: "lg", onClick: onStop, tooltip: true, shortcut: "Esc" }) : /* @__PURE__ */ React4.createElement(IconButton, { icon: "send", label: "Send", variant: "primary", size: "lg", disabled: !value.trim() || disabled, onClick: send }))));
  }

  // providers.tsx
  var React5 = __toESM(require_react());
  var PROVIDERS = {
    ollama: { name: "Ollama", location: "local" },
    mlx: { name: "Apple MLX", location: "local" },
    openai: { name: "OpenAI", location: "cloud" },
    anthropic: { name: "Anthropic", location: "cloud" },
    gemini: { name: "Google Gemini", location: "cloud" }
  };
  function ProviderBadge({ provider, locationOnly, fixture }) {
    const p = PROVIDERS[provider];
    const cloud = p.location === "cloud";
    return /* @__PURE__ */ React5.createElement("span", { className: "ss-pbadge-wrap" }, /* @__PURE__ */ React5.createElement("span", { className: cx("ss-pbadge", cloud ? "is-cloud" : "is-local"), title: cloud ? "Messages are sent to " + p.name : "Runs on this Mac" }, /* @__PURE__ */ React5.createElement(Icon, { name: cloud ? "cloud" : "device", size: 12 }), !locationOnly && /* @__PURE__ */ React5.createElement("span", { className: "ss-pbadge-name" }, p.name), /* @__PURE__ */ React5.createElement("span", { className: "ss-pbadge-loc" }, cloud ? "Cloud" : "On this Mac")), fixture && /* @__PURE__ */ React5.createElement("span", { className: "ss-fixture", title: "Sample data for UI development — not a real provider connection" }, "Fixture"));
  }
  function ModelSelector({ models, value, onChange, onConfigure, onManage, align = "start", side = "bottom" }) {
    const current = models.find((m) => m.id === value);
    const local = models.filter((m) => PROVIDERS[m.provider].location === "local");
    const cloud = models.filter((m) => PROVIDERS[m.provider].location === "cloud");
    const isCloud = current && PROVIDERS[current.provider].location === "cloud";
    const trigger = /* @__PURE__ */ React5.createElement("button", { type: "button", className: cx("ss-model-trigger", isCloud && "is-cloud"), "aria-label": "Model: " + (current ? current.name : "none selected") }, /* @__PURE__ */ React5.createElement(Icon, { name: current ? isCloud ? "cloud" : "device" : "alert", size: 14 }), /* @__PURE__ */ React5.createElement("span", { className: "ss-model-trigger-name" }, current ? current.name : "Choose a model"), current && current.status !== "available" && /* @__PURE__ */ React5.createElement(StatusIndicator, { status: current.status, compact: true }), (current == null ? void 0 : current.fixture) && /* @__PURE__ */ React5.createElement("span", { className: "ss-fixture" }, "Fixture"), /* @__PURE__ */ React5.createElement(Icon, { name: "chevron-down", size: 12 }));
    return /* @__PURE__ */ React5.createElement(Popover, { trigger, label: "Choose a model", align, side, width: 360 }, (close) => {
      const row = (m) => {
        const selectable = m.status === "available";
        const setup = m.status === "not-configured" || m.status === "not-installed";
        return /* @__PURE__ */ React5.createElement("li", { key: m.id, className: cx("ss-model-row", m.id === value && "is-selected", !selectable && "is-unselectable") }, /* @__PURE__ */ React5.createElement(
          "button",
          {
            type: "button",
            className: "ss-model-pick",
            disabled: !selectable,
            "aria-current": m.id === value || void 0,
            onClick: () => {
              onChange(m.id);
              close();
            }
          },
          /* @__PURE__ */ React5.createElement("span", { className: "ss-model-main" }, /* @__PURE__ */ React5.createElement("span", { className: "ss-model-name" }, m.name, m.fixture && /* @__PURE__ */ React5.createElement("span", { className: "ss-fixture" }, "Fixture")), /* @__PURE__ */ React5.createElement("span", { className: "ss-model-meta" }, PROVIDERS[m.provider].name, m.resources && /* @__PURE__ */ React5.createElement(React5.Fragment, null, " · ", m.resources)), m.capabilities && m.capabilities.length > 0 && /* @__PURE__ */ React5.createElement("span", { className: "ss-model-caps" }, m.capabilities.map((c) => /* @__PURE__ */ React5.createElement("span", { key: c, className: "ss-cap" }, c)))),
          /* @__PURE__ */ React5.createElement("span", { className: "ss-model-side" }, m.id === value ? /* @__PURE__ */ React5.createElement(Icon, { name: "check", size: 14, className: "ss-model-check" }) : /* @__PURE__ */ React5.createElement(StatusIndicator, { status: m.status }), m.note && /* @__PURE__ */ React5.createElement("span", { className: "ss-model-note" }, m.note))
        ), setup && onConfigure && /* @__PURE__ */ React5.createElement(Button, { size: "sm", variant: "secondary", onClick: () => {
          onConfigure(m.id);
          close();
        } }, m.status === "not-installed" ? "Install…" : "Set up"));
      };
      return /* @__PURE__ */ React5.createElement("div", { className: "ss-model-panel" }, local.length > 0 && /* @__PURE__ */ React5.createElement("section", null, /* @__PURE__ */ React5.createElement("h4", { className: "ss-model-group" }, /* @__PURE__ */ React5.createElement(Icon, { name: "device", size: 12 }), "On this Mac"), /* @__PURE__ */ React5.createElement("ul", null, local.map(row))), cloud.length > 0 && /* @__PURE__ */ React5.createElement("section", null, /* @__PURE__ */ React5.createElement("h4", { className: "ss-model-group is-cloud" }, /* @__PURE__ */ React5.createElement(Icon, { name: "cloud", size: 12 }), "Cloud"), /* @__PURE__ */ React5.createElement("p", { className: "ss-model-cloudnote" }, "Conversations with these models are sent to the provider's servers."), /* @__PURE__ */ React5.createElement("ul", null, cloud.map(row))), onManage && /* @__PURE__ */ React5.createElement("div", { className: "ss-model-foot" }, /* @__PURE__ */ React5.createElement(Button, { variant: "ghost", size: "sm", icon: "settings", onClick: () => {
        onManage();
        close();
      } }, "Manage models…")));
    });
  }

  // layout.tsx
  var React6 = __toESM(require_react());
  function AppShell({ sidebar, toolbar, children, contextPanel, contextOpen, sidebarCollapsed, height }) {
    return /* @__PURE__ */ React6.createElement("div", { className: cx("ss-shell", sidebarCollapsed && "is-collapsed", contextPanel && contextOpen && "has-context"), style: { height } }, /* @__PURE__ */ React6.createElement("div", { className: "ss-shell-side" }, sidebar), /* @__PURE__ */ React6.createElement("div", { className: "ss-shell-main" }, /* @__PURE__ */ React6.createElement("header", { className: "ss-shell-bar" }, toolbar), /* @__PURE__ */ React6.createElement("main", { className: "ss-shell-content" }, children)), contextPanel && contextOpen && /* @__PURE__ */ React6.createElement("aside", { className: "ss-shell-context", "aria-label": "Context" }, contextPanel));
  }
  var NAV = [
    { id: "voice", label: "Voice", icon: "voice", shortcut: "⌘1" },
    { id: "history", label: "History", icon: "history", shortcut: "⌘2" },
    { id: "explore", label: "Explore", icon: "explore", shortcut: "⌘3" },
    { id: "memory", label: "Memory", icon: "memory", shortcut: "⌘4" },
    { id: "automation", label: "Automation", icon: "automation", shortcut: "⌘5" }
  ];
  function Sidebar({ active, onNavigate, onNewConversation, collapsed, onToggleCollapsed, recents, activeConversation, onOpenConversation, pendingApprovals }) {
    const item = (n) => {
      const el = /* @__PURE__ */ React6.createElement(
        "button",
        {
          key: n.id,
          type: "button",
          className: cx("ss-nav", active === n.id && "is-active"),
          "aria-current": active === n.id ? "page" : void 0,
          "aria-label": collapsed ? n.label : void 0,
          onClick: () => onNavigate(n.id)
        },
        /* @__PURE__ */ React6.createElement(Icon, { name: n.icon }),
        !collapsed && /* @__PURE__ */ React6.createElement("span", { className: "ss-nav-label" }, n.label),
        n.id === "automation" && !!pendingApprovals && /* @__PURE__ */ React6.createElement("span", { className: "ss-nav-count", "aria-label": pendingApprovals + " awaiting approval" }, pendingApprovals)
      );
      return collapsed ? /* @__PURE__ */ React6.createElement(Tooltip, { key: n.id, content: n.label, shortcut: n.shortcut, side: "right" }, el) : el;
    };
    return /* @__PURE__ */ React6.createElement("nav", { className: cx("ss-sidebar", collapsed && "is-collapsed"), "aria-label": "Setshine" }, /* @__PURE__ */ React6.createElement("div", { className: "ss-sidebar-top" }, /* @__PURE__ */ React6.createElement("span", { className: "ss-brand" }, /* @__PURE__ */ React6.createElement(Mark, { size: 20 }), !collapsed && /* @__PURE__ */ React6.createElement("span", { className: "ss-wordmark" }, "Setshine")), onToggleCollapsed && /* @__PURE__ */ React6.createElement(IconButton, { icon: "sidebar", label: collapsed ? "Expand sidebar" : "Collapse sidebar", size: "sm", tooltip: true, shortcut: "⌘\\", onClick: onToggleCollapsed, className: "ss-sidebar-toggle" })), collapsed ? /* @__PURE__ */ React6.createElement(Tooltip, { content: "New conversation", shortcut: "⌘N", side: "right" }, /* @__PURE__ */ React6.createElement(IconButton, { icon: "plus", label: "New conversation", variant: "secondary", onClick: onNewConversation, className: "ss-sidebar-new" })) : /* @__PURE__ */ React6.createElement(Button, { icon: "plus", variant: "secondary", onClick: onNewConversation, className: "ss-sidebar-new" }, "New conversation", /* @__PURE__ */ React6.createElement("kbd", { className: "ss-kbd" }, "⌘N")), /* @__PURE__ */ React6.createElement("div", { className: "ss-nav-list" }, NAV.map(item)), !collapsed && recents && recents.length > 0 && /* @__PURE__ */ React6.createElement("div", { className: "ss-recents" }, /* @__PURE__ */ React6.createElement("div", { className: "ss-eyebrow" }, "Recent"), recents.map((c) => /* @__PURE__ */ React6.createElement(
      "button",
      {
        key: c.id,
        type: "button",
        className: cx("ss-recent", activeConversation === c.id && "is-active"),
        "aria-current": activeConversation === c.id ? "true" : void 0,
        onClick: () => onOpenConversation == null ? void 0 : onOpenConversation(c.id)
      },
      /* @__PURE__ */ React6.createElement("span", { className: "ss-recent-title" }, c.title),
      c.when && /* @__PURE__ */ React6.createElement("span", { className: "ss-recent-when" }, c.when)
    ))), /* @__PURE__ */ React6.createElement("div", { className: "ss-sidebar-foot" }, item({ id: "settings", label: "Settings", icon: "settings", shortcut: "⌘," })));
  }
  function SettingsRow({ title, description, children, htmlFor, stacked, disabled }) {
    const T = htmlFor ? "label" : "div";
    return /* @__PURE__ */ React6.createElement("div", { className: cx("ss-srow", stacked && "is-stacked", disabled && "is-disabled") }, /* @__PURE__ */ React6.createElement("div", { className: "ss-srow-text" }, /* @__PURE__ */ React6.createElement(T, { className: "ss-srow-title", htmlFor }, title), description && /* @__PURE__ */ React6.createElement("div", { className: "ss-srow-desc" }, description)), children && /* @__PURE__ */ React6.createElement("div", { className: "ss-srow-control" }, children));
  }
  function SettingsGroup({ title, description, children }) {
    const id = React6.useId();
    return /* @__PURE__ */ React6.createElement("section", { className: "ss-sgroup", "aria-labelledby": title ? id : void 0 }, title && /* @__PURE__ */ React6.createElement("h3", { className: "ss-sgroup-title", id }, title), description && /* @__PURE__ */ React6.createElement("p", { className: "ss-sgroup-desc" }, description), /* @__PURE__ */ React6.createElement("div", { className: "ss-sgroup-rows" }, children));
  }
  function PermissionDialog({ open, action, target, explanation, sensitive, status = "idle", error, systemPermission, remember, onRememberChange, onConfirm, onCancel, inline }) {
    const blocked = systemPermission && !systemPermission.granted;
    return /* @__PURE__ */ React6.createElement(
      Dialog,
      {
        open,
        onClose: onCancel,
        inline,
        size: "sm",
        busy: status === "running",
        icon: sensitive ? "alert" : "automation",
        tone: sensitive ? "warning" : "neutral",
        title: "Setshine wants to act on your Mac",
        footer: /* @__PURE__ */ React6.createElement(React6.Fragment, null, /* @__PURE__ */ React6.createElement(Button, { variant: "secondary", onClick: onCancel, disabled: status === "running", "data-autofocus": sensitive || void 0 }, "Don't allow"), /* @__PURE__ */ React6.createElement(Button, { variant: sensitive ? "danger" : "primary", onClick: onConfirm, loading: status === "running", disabled: blocked }, status === "failed" ? "Try again" : sensitive ? action : "Allow"))
      },
      /* @__PURE__ */ React6.createElement("dl", { className: "ss-perm" }, /* @__PURE__ */ React6.createElement("div", null, /* @__PURE__ */ React6.createElement("dt", null, "Action"), /* @__PURE__ */ React6.createElement("dd", { className: "ss-perm-action" }, action)), /* @__PURE__ */ React6.createElement("div", null, /* @__PURE__ */ React6.createElement("dt", null, "Target"), /* @__PURE__ */ React6.createElement("dd", { className: "ss-perm-target" }, target))),
      /* @__PURE__ */ React6.createElement("p", { className: "ss-perm-why" }, explanation),
      systemPermission && /* @__PURE__ */ React6.createElement("div", { className: cx("ss-perm-sys", blocked ? "is-missing" : "is-granted") }, /* @__PURE__ */ React6.createElement(Icon, { name: blocked ? "lock" : "check-circle", size: 14 }), /* @__PURE__ */ React6.createElement("span", null, systemPermission.name, ": ", blocked ? "not granted in System Settings" : "granted"), blocked && systemPermission.onOpenSettings && /* @__PURE__ */ React6.createElement("button", { type: "button", className: "ss-link", onClick: systemPermission.onOpenSettings }, "Open System Settings")),
      status === "failed" && error && /* @__PURE__ */ React6.createElement("div", { className: "ss-perm-error", role: "alert" }, /* @__PURE__ */ React6.createElement(Icon, { name: "x-circle", size: 14 }), error),
      remember !== void 0 && !sensitive && /* @__PURE__ */ React6.createElement("label", { className: "ss-check" }, /* @__PURE__ */ React6.createElement("input", { type: "checkbox", checked: remember, onChange: (e) => onRememberChange == null ? void 0 : onRememberChange(e.target.checked) }), "Always allow for ", target)
    );
  }
  return __toCommonJS(src_exports);
})();

window.Setshine = Object.assign(window.Setshine || {}, __ss);
