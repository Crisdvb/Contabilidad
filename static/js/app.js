/* JavaScript de la aplicación: tema, barra lateral, avisos, selectores y búsqueda rápida. */
(function () {
  "use strict";

  function iconos() {
    if (window.lucide && typeof window.lucide.createIcons === "function") {
      window.lucide.createIcons();
    }
  }
  window.refrescarIconos = iconos;

  function guardar(clave, valor) {
    try { localStorage.setItem(clave, valor); } catch (e) { /* almacenamiento no disponible */ }
  }
  function leer(clave) {
    try { return localStorage.getItem(clave); } catch (e) { return null; }
  }

  /* ---------- Tema claro/oscuro ---------- */
  function actualizarTema() {
    var oscuro = document.documentElement.classList.contains("dark");
    var icono = document.getElementById("themeIcon");
    var etiqueta = document.getElementById("themeSidebarLabel");
    var tooltip = document.getElementById("themeTooltip");
    if (!icono) return;
    icono.setAttribute("data-lucide", oscuro ? "sun" : "moon");
    if (etiqueta) etiqueta.textContent = oscuro ? "Modo Claro" : "Modo Oscuro";
    if (tooltip) tooltip.textContent = oscuro ? "Cambiar a Modo Claro" : "Cambiar a Modo Oscuro";
  }

  function alternarTema() {
    var oscuro = !document.documentElement.classList.contains("dark");
    document.documentElement.classList.toggle("dark", oscuro);
    guardar("tema", oscuro ? "dark" : "light");
    actualizarTema();
    iconos();
  }

  /* ---------- Barra lateral ---------- */
  var expandida = leer("sidebarExpandida") === "1";
  var abiertos = new Set(JSON.parse(leer("sidebarGrupos") || "[]"));

  function aplicarSidebar() {
    var aside = document.getElementById("mainSidebar");
    if (!aside) return;
    aside.classList.toggle("is-expanded", expandida);
    aside.classList.toggle("lg:w-64", expandida);
    aside.classList.toggle("lg:w-16", !expandida);

    var icono = document.getElementById("sidebarToggleIcon");
    if (icono) icono.setAttribute("data-lucide", expandida ? "panel-left-close" : "panel-left-open");

    document.querySelectorAll(".sidebar-expandable").forEach(function (el) {
      el.classList.toggle("hidden", !expandida);
    });

    document.querySelectorAll("[id^='submenu-']").forEach(function (panel) {
      var clave = panel.id.replace("submenu-", "");
      var abierto = expandida && abiertos.has(clave);
      panel.classList.toggle("hidden", !abierto);
      var boton = document.querySelector("[data-parent='" + clave + "']");
      if (boton) {
        boton.setAttribute("aria-expanded", abierto ? "true" : "false");
        var chev = boton.querySelector("[data-chevron]");
        if (chev) chev.classList.toggle("rotate-180", abierto);
      }
    });
    iconos();
  }

  function guardarSidebar() {
    guardar("sidebarExpandida", expandida ? "1" : "0");
    guardar("sidebarGrupos", JSON.stringify(Array.from(abiertos)));
  }

  function alternarGrupo(clave) {
    if (!expandida) {
      expandida = true;
      abiertos.add(clave);
    } else if (abiertos.has(clave)) {
      abiertos.delete(clave);
    } else {
      abiertos.add(clave);
    }
    guardarSidebar();
    aplicarSidebar();
  }

  /* ---------- Avisos (toasts) ---------- */
  function cerrarToast(el) {
    el.classList.add("opacity-0");
    setTimeout(function () { el.remove(); }, 220);
  }

  function iniciarToasts() {
    document.querySelectorAll("[data-toast]").forEach(function (el) {
      setTimeout(function () { cerrarToast(el); }, 5000);
    });
  }

  /* ---------- Selectores que envían su formulario al cambiar ---------- */
  function iniciarAutoSubmit() {
    document.querySelectorAll("form[data-auto-submit]").forEach(function (form) {
      var select = form.querySelector("select");
      if (!select) return;
      select.addEventListener("change", function () {
        var opcion = select.options[select.selectedIndex];
        if (select.hasAttribute("data-action-from-option")) {
          if (!opcion || !opcion.dataset.action) return;
          form.action = opcion.dataset.action;
        }
        form.submit();
      });
    });
  }

  /* ---------- Búsqueda rápida (Ctrl+K) ---------- */
  var temporizador = null;
  var peticion = 0;

  function modal() { return document.getElementById("quickSearchModal"); }

  function abrirBusqueda() {
    var m = modal();
    if (!m) return;
    m.classList.remove("hidden");
    var input = document.getElementById("quickSearchInput");
    input.value = "";
    buscar();
    setTimeout(function () { input.focus(); }, 40);
  }

  function cerrarBusqueda() {
    var m = modal();
    if (m) m.classList.add("hidden");
  }

  function filaResultado(item, claseCodigo) {
    var a = document.createElement("a");
    a.href = item.url;
    a.className = "w-full px-4 py-2.5 text-left hover:bg-slate-50 dark:hover:bg-[#151b27] flex items-center justify-between gap-2 text-xs";
    var texto = document.createElement("span");
    texto.className = "truncate";
    var fuerte = document.createElement("strong");
    fuerte.className = "tabular-nums-mono mr-2 " + claseCodigo;
    fuerte.textContent = item.titulo;
    texto.appendChild(fuerte);
    texto.appendChild(document.createTextNode(item.detalle));
    var etiqueta = document.createElement("span");
    etiqueta.className = "px-2 py-0.5 rounded bg-slate-100 dark:bg-[#1c2434] text-[10px] text-slate-500 shrink-0";
    etiqueta.textContent = item.estado;
    a.appendChild(texto);
    a.appendChild(etiqueta);
    return a;
  }

  function pintarResultados(datos, q) {
    var caja = document.getElementById("quickSearchResults");
    caja.textContent = "";
    datos.comprobantes.forEach(function (c) {
      caja.appendChild(filaResultado(c, "text-indigo-600 dark:text-indigo-400"));
    });
    datos.cuentas.forEach(function (c) {
      caja.appendChild(filaResultado(c, "text-emerald-600 dark:text-emerald-400"));
    });
    if (!caja.children.length) {
      var vacio = document.createElement("div");
      vacio.className = "p-6 text-center text-xs text-slate-400";
      vacio.textContent = q ? 'Sin resultados para "' + q + '"' : "Sin resultados";
      caja.appendChild(vacio);
    }
  }

  function buscar() {
    var q = document.getElementById("quickSearchInput").value.trim();
    var id = ++peticion;
    fetch(modal().dataset.url + "?q=" + encodeURIComponent(q), {
      headers: { "X-Requested-With": "XMLHttpRequest" },
      credentials: "same-origin",
    })
      .then(function (r) { return r.json(); })
      .then(function (datos) { if (id === peticion) pintarResultados(datos, q); })
      .catch(function () { /* sin red: se conserva lo mostrado */ });
  }

  /* ---------- Arranque ---------- */
  document.addEventListener("DOMContentLoaded", function () {
    // Grupo del menú de la sección actual abierto por defecto la primera vez.
    document.querySelectorAll("[id^='submenu-'][data-open-default='1']").forEach(function (p) {
      if (leer("sidebarGrupos") === null) abiertos.add(p.id.replace("submenu-", ""));
    });

    var tema = document.getElementById("themeToggleBtn");
    if (tema) tema.addEventListener("click", alternarTema);
    var toggle = document.getElementById("sidebarToggleBtn");
    if (toggle) toggle.addEventListener("click", function () {
      expandida = !expandida;
      guardarSidebar();
      aplicarSidebar();
    });
    document.querySelectorAll("[data-parent]").forEach(function (b) {
      b.addEventListener("click", function () { alternarGrupo(b.dataset.parent); });
    });
    document.querySelectorAll("[data-toast-close]").forEach(function (b) {
      b.addEventListener("click", function () { cerrarToast(b.closest("[data-toast]")); });
    });
    document.querySelectorAll("[data-open-search]").forEach(function (b) {
      b.addEventListener("click", abrirBusqueda);
    });
    document.querySelectorAll("[data-close-search]").forEach(function (b) {
      b.addEventListener("click", cerrarBusqueda);
    });

    var m = modal();
    if (m) {
      m.addEventListener("click", function (e) { if (e.target === m) cerrarBusqueda(); });
      document.getElementById("quickSearchInput").addEventListener("input", function () {
        clearTimeout(temporizador);
        temporizador = setTimeout(buscar, 200);
      });
    }

    document.addEventListener("keydown", function (e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k" && modal()) {
        e.preventDefault();
        abrirBusqueda();
      } else if (e.key === "Escape") {
        cerrarBusqueda();
      }
    });

    iniciarToasts();
    iniciarAutoSubmit();
    actualizarTema();
    aplicarSidebar();
  });
})();

