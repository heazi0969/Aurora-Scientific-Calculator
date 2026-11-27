const MAX_LEN = 300;
const MAX_FACT = 170;
const OPS = ["+", "−", "×", "÷", "^"];

const LAYOUT = [
  [
    { id: "second", text: "2nd", style: "func", kind: "toggle" },
    { id: "angle", text: "DEG", style: "func", kind: "angle" },
    { id: "(", text: "(", style: "func", kind: "open", token: "(" },
    { id: ")", text: ")", style: "func", kind: "close", token: ")" },
    { id: "back", text: "⌫", style: "ctrl", kind: "back" },
  ],
  [
    { id: "sin", text: "sin", style: "func", kind: "func", token: "sin(", altText: "sin⁻¹", altToken: "asin(" },
    { id: "cos", text: "cos", style: "func", kind: "func", token: "cos(", altText: "cos⁻¹", altToken: "acos(" },
    { id: "tan", text: "tan", style: "func", kind: "func", token: "tan(", altText: "tan⁻¹", altToken: "atan(" },
    { id: "ln", text: "ln", style: "func", kind: "func", token: "ln(", altText: "eˣ", altToken: "exp(" },
    { id: "log", text: "log", style: "func", kind: "func", token: "log(", altText: "10ˣ", altToken: "10**(" },
  ],
  [
    { id: "sqrt", text: "√", style: "func", kind: "func", token: "sqrt(", altText: "∛", altToken: "cbrt(" },
    { id: "sq", text: "x²", style: "func", kind: "post", token: "**2" },
    { id: "^", text: "xʸ", style: "func", kind: "op", token: "^" },
    { id: "π", text: "π", style: "func", kind: "const", token: "pi" },
    { id: "e", text: "e", style: "func", kind: "const", token: "e" },
  ],
  [
    { id: "7", text: "7", style: "num", kind: "digit", token: "7" },
    { id: "8", text: "8", style: "num", kind: "digit", token: "8" },
    { id: "9", text: "9", style: "num", kind: "digit", token: "9" },
    { id: "÷", text: "÷", style: "op", kind: "op", token: "÷" },
    { id: "clear", text: "AC", style: "ctrl", kind: "clear" },
  ],
  [
    { id: "4", text: "4", style: "num", kind: "digit", token: "4" },
    { id: "5", text: "5", style: "num", kind: "digit", token: "5" },
    { id: "6", text: "6", style: "num", kind: "digit", token: "6" },
    { id: "×", text: "×", style: "op", kind: "op", token: "×" },
    { id: "fact", text: "n!", style: "func", kind: "func", token: "fact(" },
  ],
  [
    { id: "1", text: "1", style: "num", kind: "digit", token: "1" },
    { id: "2", text: "2", style: "num", kind: "digit", token: "2" },
    { id: "3", text: "3", style: "num", kind: "digit", token: "3" },
    { id: "−", text: "−", style: "op", kind: "op", token: "−" },
    { id: "%", text: "%", style: "func", kind: "post", token: "*0.01" },
  ],
  [
    { id: "0", text: "0", style: "num", kind: "digit", token: "0" },
    { id: ".", text: ".", style: "num", kind: "dot", token: "." },
    { id: "ans", text: "ANS", style: "func", kind: "ans" },
    { id: "+", text: "+", style: "op", kind: "op", token: "+" },
    { id: "eq", text: "=", style: "eq", kind: "eq" },
  ],
];

const KEY_IDS = {
  0: "0", 1: "1", 2: "2", 3: "3", 4: "4", 5: "5", 6: "6", 7: "7", 8: "8", 9: "9",
  "+": "+", "-": "−", "*": "×", x: "×", "/": "÷", "^": "^",
  "(": "(", ")": ")", ".": ".", ",": ".", "%": "%",
  p: "π", e: "e", s: "sin", c: "cos", t: "tan",
  l: "ln", g: "log", r: "sqrt", "!": "fact", a: "ans",
};

function factorial(n) {
  if (n < 0 || !Number.isInteger(n)) throw new Error("Invalid input");
  if (n > MAX_FACT) throw new Error("Too large");
  let res = 1;
  for (let i = 2; i <= n; i++) res *= i;
  return res;
}

class Calculator {
  constructor() {
    this.tokens = [];
    this.deg = true;
    this.second = false;
    this.answer = null;
    this.history = "";
    this.justEvaluated = false;
    this.error = null;
    this.buttons = {};

    this.displayEl = document.getElementById("display");
    this.badgeEl = document.getElementById("badge");
    this.secEl = document.getElementById("secondary");
    this.mainEl = document.getElementById("main");
    this.gridEl = document.getElementById("grid");

    this.buildGrid();
    this.bindKeyboard();
    this.render();
  }

  buildGrid() {
    for (const row of LAYOUT) {
      for (const spec of row) {
        const btn = document.createElement("button");
        btn.textContent = spec.text;
        btn.className = `btn-${spec.style}`;
        btn.addEventListener("click", () => this.activate(spec, btn));
        this.gridEl.appendChild(btn);
        this.buttons[spec.id] = { spec, el: btn };
      }
    }
  }

  bindKeyboard() {
    window.addEventListener("keydown", (e) => {
      let id = null;
      if (e.key === "Enter" || e.key === "=") id = "eq";
      else if (e.key === "Backspace") id = "back";
      else if (e.key === "Escape" || e.key === "Delete") id = "clear";
      else if (KEY_IDS[e.key]) id = KEY_IDS[e.key];

      if (id && this.buttons[id]) {
        e.preventDefault();
        const item = this.buttons[id];
        item.el.classList.add("pressed");
        setTimeout(() => item.el.classList.remove("pressed"), 110);
        this.activate(item.spec, item.el);
      }
    });
  }

  popText(text) {
    const el = document.createElement("div");
    el.className = "pop";
    el.textContent = text;
    this.displayEl.appendChild(el);
    setTimeout(() => el.remove(), 360);
  }

  activate(spec, btnEl) {
    const useAlt = this.second && spec.altToken;
    const token = useAlt ? spec.altToken : spec.token;
    let popup = useAlt ? spec.altText : spec.text;
    if (spec.kind === "angle") popup = this.deg ? "RAD" : "DEG";

    this.popText(popup);
    this.handle(spec.kind, token);
  }

  handle(kind, token) {
    this.error = null;
    if (kind === "toggle") {
      this.second = !this.second;
      this.refreshSecond();
    } else if (kind === "angle") {
      this.deg = !this.deg;
      this.buttons.angle.el.textContent = this.deg ? "DEG" : "RAD";
    } else if (kind === "clear") {
      this.tokens = [];
      this.history = "";
      this.justEvaluated = false;
    } else if (kind === "back") {
      if (this.tokens.length) this.tokens.pop();
      this.justEvaluated = false;
      this.history = "";
    } else if (kind === "eq") {
      this.equals();
    } else {
      this.insert(kind, token);
    }
    this.render();
  }

  refreshSecond() {
    for (const { spec, el } of Object.values(this.buttons)) {
      if (spec.altText) {
        el.textContent = this.second ? spec.altText : spec.text;
      }
    }
    this.buttons.second.el.classList.toggle("btn-active", this.second);
  }

  isValue(tok) {
    if (!tok) return false;
    const last = tok[tok.length - 1];
    return /\d/.test(last) || [")", "pi", "e", "**2", "*0.01"].includes(tok);
  }

  insert(kind, token) {
    if (this.justEvaluated && ["digit", "dot", "func", "const", "open", "ans"].includes(kind)) {
      this.tokens = [];
      this.history = "";
    }
    this.justEvaluated = false;
    if (this.tokens.length >= MAX_LEN / 2) return;

    const t = this.tokens;
    const prev = t.length ? t[t.length - 1] : "";
    const prevVal = this.isValue(prev);

    if (kind === "digit") {
      if (prevVal && !/\d$/.test(prev)) t.push("×");
      t.push(token);
    } else if (kind === "dot") {
      let i = t.length - 1;
      while (i >= 0 && (/^\d+$/.test(t[i]) || t[i] === ".")) {
        if (t[i] === ".") return;
        i--;
      }
      if (/^\d+$/.test(prev)) t.push(".");
      else {
        if (prevVal) t.push("×");
        t.push("0", ".");
      }
    } else if (kind === "op") {
      while (t.length && OPS.includes(t[t.length - 1]) && !(token === "−" && ["×", "÷", "^"].includes(t[t.length - 1]))) {
        t.pop();
      }
      if (!t.length && token !== "−") {
        if (this.answer === null) return;
        t.push(this.answer);
      } else if (t.length && t[t.length - 1].endsWith("(") && token !== "−") {
        return;
      }
      t.push(token);
    } else if (kind === "open") {
      if (prevVal) t.push("×");
      t.push("(");
    } else if (kind === "close") {
      const opens = t.filter((x) => x.endsWith("(")).length - t.filter((x) => x === ")").length;
      if (opens > 0 && prevVal) t.push(")");
    } else if (kind === "func" || kind === "const") {
      if (prevVal) t.push("×");
      t.push(token);
    } else if (kind === "ans") {
      if (this.answer === null) return;
      if (prevVal) t.push("×");
      t.push(this.answer);
    } else if (kind === "post") {
      if (prevVal) t.push(token);
    }
  }

  toExpr() {
    const toRad = (v) => (this.deg ? (v * Math.PI) / 180 : v);
    const fromRad = (v) => (this.deg ? (v * 180) / Math.PI : v);

    const sin = (v) => Math.sin(toRad(v));
    const cos = (v) => Math.cos(toRad(v));
    const tan = (v) => {
      const r = toRad(v);
      if (Math.abs(Math.cos(r)) < 1e-12) throw new Error("Undefined");
      return Math.tan(r);
    };
    const asin = (v) => {
      if (v < -1 || v > 1) throw new Error("Invalid input");
      return fromRad(Math.asin(v));
    };
    const acos = (v) => {
      if (v < -1 || v > 1) throw new Error("Invalid input");
      return fromRad(Math.acos(v));
    };
    const atan = (v) => fromRad(Math.atan(v));
    const ln = (v) => {
      if (v <= 0) throw new Error("Invalid input");
      return Math.log(v);
    };
    const log = (v) => {
      if (v <= 0) throw new Error("Invalid input");
      return Math.log10(v);
    };
    const exp = (v) => Math.exp(v);
    const sqrt = (v) => {
      if (v < 0) throw new Error("Invalid input");
      return Math.sqrt(v);
    };
    const cbrt = (v) => Math.cbrt(v);
    const fact = (v) => factorial(v);
    const pi = Math.PI;
    const e = Math.E;

    let expr = this.tokens
      .map((tok) => {
        if (tok === "×") return "*";
        if (tok === "÷") return "/";
        if (tok === "−") return "-";
        if (tok === "^") return "**";
        return tok;
      })
      .join("");

    if (expr.length > MAX_LEN) throw new Error("Too long");
    const openCount = (expr.match(/\(/g) || []).length - (expr.match(/\)/g) || []).length;
    if (openCount > 0 && openCount < 50) expr += ")".repeat(openCount);

    // eslint-disable-next-line no-new-func
    const fn = new Function(
      "sin", "cos", "tan", "asin", "acos", "atan", "ln", "log", "exp", "sqrt", "cbrt", "fact", "pi", "e",
      `"use strict"; return (${expr});`
    );
    const val = fn(sin, cos, tan, asin, acos, atan, ln, log, exp, sqrt, cbrt, fact, pi, e);
    if (typeof val !== "number" || !Number.isFinite(val)) throw new Error("Overflow");
    if (Math.abs(val) < 1e-12) return "0";
    if (Number.isInteger(val) && Math.abs(val) < 1e15) return String(val);
    return Number(val.toPrecision(12)).toString();
  }

  equals() {
    if (!this.tokens.length || this.justEvaluated) return;
    try {
      const result = this.toExpr();
      this.history = this.pretty() + " =";
      this.answer = result.replace("-", "−");
      this.tokens = [this.answer];
      this.justEvaluated = true;
    } catch (err) {
      this.error = err.message || "Invalid expression";
    }
  }

  pretty() {
    const labelMap = { "**2": "²", "*0.01": "%", pi: "π", sqrt: "√", cbrt: "∛", fact: "n!" };
    return this.tokens
      .map((x) => {
        const clean = labelMap[x] || x;
        return OPS.includes(clean) ? ` ${clean} ` : clean;
      })
      .join("")
      .trim();
  }

  preview() {
    if (this.justEvaluated || !this.tokens.length) return "";
    try {
      const val = this.toExpr().replace("-", "−");
      return val === this.tokens.join("") ? "" : `= ${val}`;
    } catch {
      return "";
    }
  }

  render() {
    this.badgeEl.textContent = (this.deg ? "DEG" : "RAD") + (this.second ? "  ·  2ND" : "");
    const pretty = this.pretty();
    this.mainEl.classList.remove("error");

    if (this.error) {
      this.mainEl.textContent = this.error;
      this.mainEl.classList.add("error");
      this.secEl.textContent = pretty;
    } else if (this.justEvaluated) {
      this.mainEl.textContent = pretty || "0";
      this.secEl.textContent = this.history;
    } else {
      this.mainEl.textContent = pretty || "0";
      this.secEl.textContent = this.preview();
    }
  }
}

new Calculator();