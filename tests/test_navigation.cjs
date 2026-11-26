const fs = require("fs");
const vm = require("vm");
const assert = require("assert/strict");
class Element {
  constructor() {
    this.children = [];
    this.options = [];
    this.files = [];
    this.value = "";
    this.style = {};
    this.dataset = {};
    this.listeners = {};
    this.attributes = {};
    this.innerText = "";
  }
  set innerHTML(value) {
    this.children = [];
    this.options = [];
  }
  appendChild(item) {
    this.children.push(item);
    this.options.push(item);
  }
  addEventListener(type, fn) {
    (this.listeners[type] ??= []).push(fn);
  }
  async dispatch(type, event = {}) {
    for (const fn of this.listeners[type] ?? []) await fn(event);
  }
  setAttribute(key, value) {
    this.attributes[key] = value;
  }
  removeAttribute(key) { delete this.attributes[key]; }
  focus() {
    this.focused = true;
    document.activeElement=this;
  }
  select() { this.selectionStart=0;this.selectionEnd=this.value.length; }
  showModal() { this.open=true; }
  close() { this.open=false; for(const fn of this.listeners.close || []) fn(); }
  click() {
    return this.dispatch("click");
  }
}
const elements = {};
const document = {
  listeners: {},
  getElementById: (id) => (elements[id] ??= new Element()),
  createElement: () => new Element(),
  addEventListener(type, fn) { (this.listeners[type] ??= []).push(fn); },
};
const context = vm.createContext({
  document,
  window: { innerWidth: 390, addEventListener() {} },
  MutationObserver: class {
    observe() {}
  },
  fetch: async () => ({ ok: true, json: async () => ({ courses: [], chats: [], documents: [] }) }),
  TextDecoder,
  console,
  XMLHttpRequest: class {},
  FormData: class {},
});
const html = fs.readFileSync(require("path").join(__dirname, "../frontend/index.html"), "utf8");
assert.match(html, /<script\s+src="app\.js"\s+defer><\/script>/);
assert.match(html, /href="styles\.css"/);
assert.doesNotMatch(html, /id="(?:documentsTab|chatTab|mobileScope)"/);
const sidebarHTML=html.slice(html.indexOf('<aside class="sidebar"'),html.indexOf('</aside>'));
assert.doesNotMatch(sidebarHTML,/id="noteFile"/);
assert.match(html,/<aside id="documentInspector"[^>]*hidden/);
assert.match(html,/<form id="renameConversationForm" novalidate>/);
assert.match(html,/<button id="saveConversationRename" class="primary" type="submit">Save changes/);
const css=fs.readFileSync(require('path').join(__dirname,'../frontend/styles.css'),'utf8');
const libraryBase=css.match(/\.library-layout\s*\{([^}]+)\}/)[1];
assert.match(libraryBase,/grid-template-columns:\s*minmax\(0,\s*1fr\)/);
assert.match(libraryBase,/width:\s*100%/);
assert.match(libraryBase,/max-width:\s*1120px/);
assert.match(css,/@container ash-library\s*\(min-width:\s*760px\)/);
assert.match(css,/\.library-layout > section\s*\{[^}]*min-width:\s*0/);
assert.match(css,/\.document-title\s*\{[^}]*overflow-wrap:\s*anywhere/);
assert.doesNotMatch(css,/minmax\(255px/);
assert.doesNotMatch(css,/overflow-x:\s*hidden/);
const source = fs.readFileSync(require("path").join(__dirname, "../frontend/app.js"), "utf8");
vm.runInContext(source, context);
(async () => {
  await new Promise(setImmediate);
  await elements.menuButton.click();
  assert.equal(elements.app.dataset.sidebar, "open");
  assert.equal(elements.menuButton.attributes["aria-expanded"], "true");
  assert.equal(elements.closeSidebar.focused,true);
  await elements.closeSidebar.click();
  assert.equal(elements.app.dataset.sidebar, "closed");
  await elements.libraryNav.click();
  assert.equal(elements.app.dataset.view, "library");
  assert.equal(elements.libraryNav.attributes["aria-current"], "page");
  assert.equal(elements.conversationPanel.hidden,true);
  assert.equal(elements.libraryPanel.hidden,false);
  assert.equal(elements.libraryHeading.focused,true);
  for(const width of [390,768,1024,1440]) {
    context.window.innerWidth=width;
    vm.runInContext('setWorkspaceView("library")',context);
    assert.equal(elements.libraryPanel.hidden,false);
    assert.equal(elements.conversationPanel.hidden,true);
    assert.equal(elements.app.dataset.view,'library');
  }
  context.window.innerWidth=390;
  vm.runInContext("openInspector('course notes.pdf','7')",context);
  assert.equal(elements.app.dataset.inspector,"open");
  assert.equal(elements.sourceFrame.src,"http://127.0.0.1:8000/documents/course%20notes.pdf/preview#page=7");
  assert.equal(elements.conversationPanel.inert,true);
  assert.equal(elements.workspaceHeader.inert,true);
  assert.equal(elements.documentInspector.attributes['aria-modal'],'true');
  const modal=vm.runInContext("requestConversationDeletion({title:'Keyboard confirmation'},document.getElementById('libraryNav'))",context);
  assert.equal(elements.deleteConversationDialog.open,true);
  assert.equal(document.activeElement,elements.cancelConversationDelete);
  for(const fn of document.listeners.keydown) await fn({key:'Escape'});
  assert.equal(elements.app.dataset.inspector,'open');
  let nativeCancel=false;
  await elements.deleteConversationDialog.dispatch('cancel',{preventDefault(){nativeCancel=true;}});
  assert.equal(await modal,false);
  assert.equal(nativeCancel,true);
  assert.equal(document.activeElement,elements.libraryNav);
  const rename=vm.runInContext("requestConversationRename({id:1,title:'Original title'},document.getElementById('libraryNav'))",context);
  assert.equal(elements.renameConversationTitle.value,'Original title');
  assert.equal(elements.renameConversationTitle.selectionEnd,'Original title'.length);
  for(const fn of document.listeners.keydown) await fn({key:'Escape'});
  assert.equal(elements.app.dataset.inspector,'open');
  await elements.renameConversationDialog.dispatch('cancel',{preventDefault(){}});
  assert.equal(await rename,null);
  assert.equal(document.activeElement,elements.libraryNav);
  for(const fn of document.listeners.keydown) await fn({key:'Escape'});
  assert.equal(elements.app.dataset.inspector,"closed");
  assert.equal(elements.workspaceHeader.inert,false);
  context.window.innerWidth=1440;
  vm.runInContext("openInspector('notes.txt',null)",context);
  assert.equal(elements.workspaceHeader.inert,false);
  assert.equal(elements.documentInspector.attributes.role,'complementary');
  assert.equal(elements.documentInspector.attributes['aria-modal'],undefined);
  context.window.innerWidth=1024;
  vm.runInContext('syncOverlayState()',context);
  assert.equal(elements.workspaceHeader.inert,true);
  await elements.closeInspector.click();
  vm.runInContext("openInspector('slides.pptx','iv')",context);
  assert.equal(elements.sourceFrame.hidden,true);
  assert.equal(elements.sourceFrame.src,'about:blank');
  assert.equal(elements.inspectorPage.innerText,'Recorded page: iv');
  assert.match(elements.inspectorStatus.innerText,/No supported preview/);
  await elements.closeInspector.click();
  context.window.innerWidth=390;
  await elements.newChatButton.click();
  assert.equal(elements.app.dataset.view, "chat");
  assert.equal(elements.exploreNav.attributes["aria-current"], "page");
  assert.equal(elements.question.focused, true);
  await elements.noteFile.dispatch("change");
  assert.equal(elements.uploadOptions.open, true);
  let prevented = false;
  await elements.question.dispatch("keydown", {
    key: "Enter",
    isComposing: false,
    preventDefault() {
      prevented = true;
    },
  });
  assert.equal(prevented, true);
  assert.equal(elements.answer.innerText, "Please enter a question.");
  console.log(
    "Navigation passed: mobile sidebar, panel switching, inspector modes, modal Escape isolation, Library sizing CSS contracts, new-chat return, upload expansion, Enter submission.",
  );
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
