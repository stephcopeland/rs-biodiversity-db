// Minimal DOM shim covering only what site/src/app.js touches, so its real
// code can run under Node's built-in test runner without a browser.
"use strict";

class El {
  constructor(tag) {
    this.tag = tag;
    this._value = "";
    this._listeners = {};
    this._innerHTML = "";
    this.children = [];
    this.hidden = false;
    this.textContent = "";
  }
  addEventListener(ev, fn) {
    this._listeners[ev] = fn;
  }
  appendChild(child) {
    this.children.push(child);
  }
  set innerHTML(v) {
    this._innerHTML = v;
    this.children = [];
  }
  get innerHTML() {
    return this._innerHTML;
  }
  set value(v) {
    this._value = v;
  }
  get value() {
    return this._value;
  }
}

// Fresh document per call: each test gets its own element registry so one
// test's filter selections can't leak into the next.
function createDocument() {
  const elements = new Map();
  function getOrCreate(id) {
    if (!elements.has(id)) {
      elements.set(id, new El("div"));
    }
    return elements.get(id);
  }
  return {
    getOrCreate,
    document: {
      getElementById: getOrCreate,
      querySelector(sel) {
        if (sel === "#results tbody") return getOrCreate("__tbody");
        return getOrCreate(sel);
      },
      createElement(tag) {
        return new El(tag);
      },
    },
  };
}

module.exports = { createDocument };
