/* Editor de comprobantes: líneas dinámicas, totales en vivo y estado del botón Contabilizar. */
(function () {
  "use strict";
  var cuerpo = document.getElementById("lineas");
  var plantilla = document.getElementById("plantilla-linea");
  var total = document.getElementById("id_lineas-TOTAL_FORMS");
  if (!cuerpo || !plantilla || !total) return;

  var btnContabilizar = document.getElementById("btnInsertar");
  var indicador = document.getElementById("indicador-cuadre");
  var elDebe = document.getElementById("total-debe");
  var elHaber = document.getElementById("total-haber");
  var elDif = document.getElementById("diferencia");
  var formato = new Intl.NumberFormat("es-VE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  function numero(input) {
    var v = parseFloat(input.value);
    return isNaN(v) ? 0 : v;
  }
  function ves(n) { return formato.format(n); }
  function icono(nombre) {
    var i = document.createElement("i");
    i.setAttribute("data-lucide", nombre);
    i.className = "w-4 h-4";
    return i;
  }
  function indicar(clase, nombreIcono, texto) {
    indicador.className = "flex items-center gap-2 text-xs " + clase;
    indicador.textContent = "";
    indicador.appendChild(icono(nombreIcono));
    var s = document.createElement("span");
    s.textContent = texto;
    indicador.appendChild(s);
    if (window.refrescarIconos) window.refrescarIconos();
  }

  function filasVisibles() {
    return Array.prototype.filter.call(cuerpo.querySelectorAll("tr.linea"), function (f) {
      return !f.classList.contains("hidden");
    });
  }

  function recalcular() {
    var debe = 0, haber = 0, completas = 0;
    filasVisibles().forEach(function (fila) {
      var d = numero(fila.querySelector(".monto-debe"));
      var h = numero(fila.querySelector(".monto-haber"));
      var cuenta = fila.querySelector("select").value;
      debe += d;
      haber += h;
      if (cuenta && (d > 0 || h > 0)) completas += 1;
    });
    var dif = Math.round((debe - haber) * 100) / 100;
    var cuadra = debe > 0 && dif === 0;
    elDebe.textContent = ves(debe);
    elHaber.textContent = ves(haber);
    elDif.textContent = ves(Math.abs(dif));
    elDif.className = "text-xs font-bold " + (debe === 0 && haber === 0 ? "text-slate-400" : (dif === 0 ? "text-emerald-500" : "text-rose-500"));

    var listo = cuadra && completas >= 2 && completas === filasVisibles().length;
    if (btnContabilizar) btnContabilizar.disabled = !listo;

    if (debe === 0 && haber === 0) {
      indicar("text-slate-500 dark:text-slate-400", "sliders-horizontal", "Ingresa montos para verificar partida doble");
    } else if (!cuadra) {
      indicar("text-rose-600 dark:text-rose-400 font-semibold", "alert-circle", "Descuadrado por " + ves(Math.abs(dif)));
    } else if (!listo) {
      indicar("text-amber-600 dark:text-amber-400 font-medium", "info", "Cuadrado: completa cuentas e importes (mínimo 2 líneas)");
    } else {
      indicar("text-emerald-600 dark:text-emerald-400 font-semibold", "check-circle-2", "Asiento cuadrado · Listo para insertar");
    }
  }

  document.getElementById("agregar-linea").addEventListener("click", function () {
    var indice = parseInt(total.value, 10);
    cuerpo.insertAdjacentHTML("beforeend", plantilla.innerHTML.replace(/__prefix__/g, indice));
    total.value = indice + 1;
    if (window.refrescarIconos) window.refrescarIconos();
    recalcular();
  });

  cuerpo.addEventListener("input", function (e) {
    var fila = e.target.closest("tr.linea");
    if (!fila) return;
    // Una línea es debe o haber: al escribir en un lado se limpia el otro.
    if (e.target.classList.contains("monto-debe") && numero(e.target) > 0) fila.querySelector(".monto-haber").value = "";
    if (e.target.classList.contains("monto-haber") && numero(e.target) > 0) fila.querySelector(".monto-debe").value = "";
    recalcular();
  });
  // Nombre de la cuenta bajo el código (las opciones son "código · nombre").
  function mostrarNombreCuenta(select) {
    var caption = select.closest("td").querySelector("[data-cuenta-nombre]");
    if (!caption) return;
    var texto = select.options[select.selectedIndex] ? select.options[select.selectedIndex].text : "";
    var partes = texto.split(" · ");
    caption.textContent = select.value && partes.length > 1 ? partes.slice(1).join(" · ") : "";
    caption.title = caption.textContent;
  }

  cuerpo.addEventListener("change", function (e) {
    if (e.target.tagName === "SELECT") mostrarNombreCuenta(e.target);
    recalcular();
  });

  // Muestra el nombre en las filas que ya llegan con una cuenta elegida.
  cuerpo.querySelectorAll("select").forEach(mostrarNombreCuenta);

  cuerpo.addEventListener("click", function (e) {
    var boton = e.target.closest(".quitar-linea");
    if (!boton) return;
    var fila = boton.closest("tr.linea");
    // Se marca DELETE para que el servidor la descarte, y se oculta la fila (y su sub-fila de errores si existe).
    fila.querySelector("input[type=checkbox][name$='-DELETE']").checked = true;
    fila.classList.add("hidden");
    if (fila.nextElementSibling && fila.nextElementSibling.classList.contains("linea-errores")) {
      fila.nextElementSibling.classList.add("hidden");
    }
    recalcular();
  });

  recalcular();
})();
