/* Here to There page runtime: renders page templates with state, loops, conditions, events and shared pieces (like the site header). */
(function () {
  'use strict';

  function DCLogic(props) {
    this.props = props || {};
    this.state = {};
  }
  DCLogic.prototype.setState = function (patch, cb) {
    var next = typeof patch === 'function' ? patch(this.state, this.props) : patch;
    this.state = Object.assign({}, this.state, next || {});
    schedule(this, cb);
  };
  DCLogic.prototype.forceUpdate = function (cb) { schedule(this, cb); };
  window.DCLogic = DCLogic;

  var queue = [], cbs = [], flushing = false;
  function schedule(comp, cb) {
    if (cb) cbs.push(cb);
    if (!comp.__mounted) return;
    if (queue.indexOf(comp) < 0) queue.push(comp);
    if (flushing) return;
    flushing = true;
    Promise.resolve().then(function () {
      flushing = false;
      var list = queue; queue = [];
      list.forEach(function (c) { render(c); });
      var fns = cbs; cbs = [];
      fns.forEach(function (f) { try { f(); } catch (e) { console.error(e); } });
    });
  }

  var HOLE = /\{\{\s*([^}]*?)\s*\}\}/g;
  var WHOLE = /^\s*\{\{\s*([^}]*?)\s*\}\}\s*$/;

  function lookup(scope, path) {
    if (path === 'true') return true;
    if (path === 'false') return false;
    if (path === 'null') return null;
    if (/^-?\d+(\.\d+)?$/.test(path)) return Number(path);
    if (/^(['"]).*\1$/.test(path)) return path.slice(1, -1);
    var parts = path.split('.');
    var v = scope;
    for (var i = 0; i < parts.length; i++) {
      if (v == null) return undefined;
      v = v[parts[i]];
    }
    return v;
  }
  function interp(str, scope) {
    return str.replace(HOLE, function (_, p) {
      var v = lookup(scope, p);
      return v == null || v === false ? '' : String(v);
    });
  }
  function isTpl(node) {
    return node.nodeType === 1 && node.localName === 'template' && node.hasAttribute('data-sc');
  }
  function tplChildren(node) {
    return node.content ? node.content.childNodes : node.childNodes;
  }

  function eventName(attr, el) {
    var t = attr.slice(2).toLowerCase();
    if (t === 'change') {
      var tag = el.localName, type = (el.getAttribute('type') || '').toLowerCase();
      if ((tag === 'input' && type !== 'checkbox' && type !== 'radio') || tag === 'textarea') t = 'input';
    }
    if (t === 'doubleclick') t = 'dblclick';
    if (t === 'mouseenter' || t === 'mouseleave') return t;
    return t;
  }

  function buildList(nodes, scope, out) {
    for (var i = 0; i < nodes.length; i++) buildNode(nodes[i], scope, out);
  }

  function buildNode(node, scope, out) {
    if (node.nodeType === 3) {
      var t = node.nodeValue;
      out.push(document.createTextNode(t.indexOf('{{') >= 0 ? interp(t, scope) : t));
      return;
    }
    if (node.nodeType !== 1) return;
    if (isTpl(node)) {
      var kind = node.getAttribute('data-sc');
      if (kind === 'if') {
        var m = WHOLE.exec(node.getAttribute('data-value') || '');
        var v = m ? lookup(scope, m[1]) : node.getAttribute('data-value');
        if (v) buildList(tplChildren(node), scope, out);
      } else if (kind === 'for') {
        var lm = WHOLE.exec(node.getAttribute('data-list') || '');
        var list = lm ? lookup(scope, lm[1]) : null;
        var as = node.getAttribute('data-as') || 'item';
        if (list && list.length) {
          for (var k = 0; k < list.length; k++) {
            var s = Object.create(scope);
            s[as] = list[k];
            s.$index = k;
            buildList(tplChildren(node), s, out);
          }
        }
      }
      return;
    }
    if (node.localName === 'dc-import') {
      var host = document.createElement('div');
      host.setAttribute('data-h2t-child', node.getAttribute('name') || '');
      var cprops = {};
      Array.prototype.forEach.call(node.attributes, function (at) {
        if (at.name === 'name' || at.name.indexOf('hint-') === 0) return;
        var key = at.name.replace(/-([a-z])/g, function (_, c) { return c.toUpperCase(); });
        var wm = WHOLE.exec(at.value);
        cprops[key] = wm ? lookup(scope, wm[1]) : interp(at.value, scope);
      });
      host.__props = cprops;
      out.push(host);
      return;
    }
    var el = node.cloneNode(false);
    var props = null, handlers = null;
    var attrs = Array.prototype.slice.call(node.attributes);
    for (var a = 0; a < attrs.length; a++) {
      var name = attrs[a].name, val = attrs[a].value;
      if (name.indexOf('hint-') === 0) { el.removeAttribute(name); continue; }
      if (val.indexOf('{{') < 0) continue;
      var whole = WHOLE.exec(val);
      if (name.length > 2 && name.indexOf('on') === 0 && whole) {
        el.removeAttribute(name);
        var fn = lookup(scope, whole[1]);
        if (typeof fn === 'function') { (handlers = handlers || {})[eventName(name, node)] = fn; }
        continue;
      }
      var out2 = whole ? lookup(scope, whole[1]) : interp(val, scope);
      if (name.indexOf('aria-') === 0 && typeof out2 === 'boolean') { el.setAttribute(name, out2 ? 'true' : 'false'); continue; }
      if (out2 === false || out2 == null) { el.removeAttribute(name); }
      else if (out2 === true) { el.setAttribute(name, ''); }
      else { el.setAttribute(name, String(out2)); }
      if (name === 'value' || name === 'checked') { (props = props || {})[name] = out2; }
    }
    if (handlers) el.__h = handlers;
    if (props) el.__p = props;
    var kids = [];
    buildList(node.childNodes, scope, kids);
    for (var j = 0; j < kids.length; j++) el.appendChild(kids[j]);
    out.push(el);
  }

  function bind(el) {
    if (!el.__h) return;
    el.__l = el.__l || {};
    Object.keys(el.__h).forEach(function (t) {
      if (el.__l[t]) return;
      el.__l[t] = true;
      el.addEventListener(t, function (e) {
        var f = el.__h && el.__h[t];
        if (f) f(e);
      });
    });
  }
  function bindTree(root) {
    if (root.nodeType !== 1) return;
    bind(root);
    var all = root.querySelectorAll('*');
    for (var i = 0; i < all.length; i++) bind(all[i]);
  }
  function applyProps(el) {
    var p = el.__p;
    if (!p) return;
    if ('value' in p) {
      var v = p.value == null ? '' : String(p.value);
      if (el.value !== v) el.value = v;
    }
    if ('checked' in p) el.checked = !!p.checked;
  }
  function applyPropsTree(root) {
    if (root.nodeType !== 1) return;
    var all = root.querySelectorAll('*');
    for (var i = all.length - 1; i >= 0; i--) applyProps(all[i]);
    applyProps(root);
  }

  function morphChildren(live, next) {
    var a = Array.prototype.slice.call(live.childNodes);
    var n = next.length;
    for (var i = 0; i < n; i++) {
      var b = next[i], cur = a[i];
      if (!cur) { live.appendChild(b); bindTree(b); applyPropsTree(b); continue; }
      if (cur.nodeType === b.nodeType && cur.nodeName === b.nodeName && cur.namespaceURI === b.namespaceURI &&
          (cur.nodeType !== 1 || cur.getAttribute('data-h2t-child') === b.getAttribute('data-h2t-child'))) {
        morphNode(cur, b);
      } else {
        live.replaceChild(b, cur); bindTree(b); applyPropsTree(b);
      }
    }
    for (var j = a.length - 1; j >= n; j--) live.removeChild(a[j]);
  }
  function morphNode(cur, b) {
    if (cur.nodeType === 3) { if (cur.nodeValue !== b.nodeValue) cur.nodeValue = b.nodeValue; return; }
    if (cur.hasAttribute && cur.hasAttribute('data-h2t-child')) return; /* a shared piece renders itself */
    var i, ca = cur.attributes, ba = b.attributes;
    for (i = ca.length - 1; i >= 0; i--) { if (!b.hasAttribute(ca[i].name)) cur.removeAttribute(ca[i].name); }
    for (i = 0; i < ba.length; i++) { if (cur.getAttribute(ba[i].name) !== ba[i].value) cur.setAttribute(ba[i].name, ba[i].value); }
    cur.__h = b.__h; cur.__p = b.__p;
    bind(cur);
    morphChildren(cur, Array.prototype.slice.call(b.childNodes));
    applyProps(cur);
  }

  var defs = {};
  function mountChildren(root) {
    var hosts = root.querySelectorAll('[data-h2t-child]');
    for (var i = 0; i < hosts.length; i++) {
      var h = hosts[i];
      if (h.__comp) continue;
      var name = h.getAttribute('data-h2t-child');
      var d = defs[name];
      if (!d) continue;
      h.style.display = 'contents';
      h.__comp = start(d.Component, d.tpl, h, h.__props || {});
    }
  }

  function render(comp) {
    var vals;
    try { vals = comp.renderVals ? comp.renderVals() : {}; } catch (e) { console.error(e); return; }
    var out = [];
    buildList(tplChildren(comp.__tpl), vals || {}, out);
    morphChildren(comp.__root, out);
    mountChildren(comp.__root);
  }

  function start(Component, tpl, root, props) {
    var comp = new Component(props || {});
    comp.props = props || {};
    if (!comp.state) comp.state = {};
    comp.__tpl = tpl; comp.__root = root;
    render(comp);
    comp.__mounted = true;
    if (comp.componentDidMount) { try { comp.componentDidMount(); } catch (e) { console.error(e); } }
    return comp;
  }

  window.H2T = {
    define: function (name, Component) {
      defs[name] = { Component: Component, tpl: document.getElementById('h2t-tpl-' + name) };
    },
    mount: function (Component) {
      var go = function () {
        start(Component, document.getElementById('h2t-template'), document.getElementById('h2t-root'));
      };
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go); else go();
    }
  };
})();
