(function () {
  "use strict";

  // Interaccion social del oyente: Me gusta [data-favorito], Seguir
  // [data-seguir] y calificacion [data-calificacion]. Delegacion de eventos:
  // funciona tambien con las filas/tarjetas que crea player.js al vuelo.

  function buscarWidget(elemento) {
    var nodo = elemento;
    while (nodo && nodo !== document.body) {
      if (nodo.classList && nodo.classList.contains("calificacion-widget")) {
        return nodo;
      }
      nodo = nodo.parentNode;
    }
    return elemento.parentNode;
  }

  function mensajeEn(elemento, texto) {
    var widget = buscarWidget(elemento);
    if (!widget) {
      return;
    }
    var mensaje = widget.querySelector("[data-calificacion-mensaje]");
    if (mensaje) {
      mensaje.textContent = texto;
    }
  }

  async function pedirJson(url, opciones) {
    var respuesta = await fetch(url, opciones);
    if (respuesta.status === 401) {
      window.location.href = "/login";
      throw new Error("Sesion expirada");
    }
    var datos = {};
    try {
      datos = await respuesta.json();
    } catch (error) {
      datos = {};
    }
    if (!respuesta.ok) {
      throw new Error(datos.error || "No se pudo completar la solicitud.");
    }
    return datos;
  }

  async function alternarFavorito(boton) {
    var idCancion = boton.getAttribute("data-id-cancion");
    if (!idCancion) {
      return;
    }
    boton.disabled = true;
    try {
      var datos = await pedirJson("/api/canciones/" + idCancion + "/favorito", {
        method: "POST",
      });
      document
        .querySelectorAll('[data-favorito][data-id-cancion="' + idCancion + '"]')
        .forEach(function (otro) {
          otro.classList.toggle("activo", datos.es_favorito);
          otro.setAttribute("aria-pressed", String(datos.es_favorito));
        });
    } catch (error) {
      if (error.message !== "Sesion expirada") {
        mensajeEn(boton, error.message);
      }
    } finally {
      boton.disabled = false;
    }
  }

  async function alternarSeguir(boton) {
    var idArtista = boton.getAttribute("data-id-artista");
    if (!idArtista) {
      return;
    }
    boton.disabled = true;
    try {
      var datos = await pedirJson("/api/artistas/" + idArtista + "/seguir", {
        method: "POST",
      });
      document
        .querySelectorAll('[data-seguir][data-id-artista="' + idArtista + '"]')
        .forEach(function (otro) {
          otro.classList.toggle("activo", datos.lo_sigo);
          otro.setAttribute("aria-pressed", String(datos.lo_sigo));
          otro.textContent = datos.lo_sigo ? "Siguiendo" : "Seguir";
        });
      var contador = document.querySelector(
        '[data-total-seguidores="' + idArtista + '"]'
      );
      if (contador) {
        var actual = parseInt(contador.textContent, 10) || 0;
        contador.textContent = String(actual + (datos.lo_sigo ? 1 : -1));
      }
    } catch (error) {
      if (error.message !== "Sesion expirada") {
        mensajeEn(boton, error.message);
      }
    } finally {
      boton.disabled = false;
    }
  }

  async function enviarCalificacion(select) {
    var idCancion = select.getAttribute("data-id-cancion");
    var puntaje = parseInt(select.value, 10);
    if (!idCancion || !puntaje) {
      return;
    }
    try {
      var datos = await pedirJson(
        "/api/canciones/" + idCancion + "/calificacion",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ puntaje: puntaje }),
        }
      );
      document
        .querySelectorAll(
          '[data-calificacion][data-id-cancion="' + idCancion + '"]'
        )
        .forEach(function (otro) {
          otro.value = String(datos.puntaje);
          var aviso = buscarWidget(otro).querySelector(
            "[data-calificacion-aviso]"
          );
          if (aviso) {
            aviso.hidden = true;
          }
        });
      mensajeEn(select, "Calificacion guardada.");
    } catch (error) {
      if (error.message !== "Sesion expirada") {
        mensajeEn(select, error.message);
      }
      select.value = "";
    }
  }

  async function pedirRecomendacion(boton) {
    var salida = document.getElementById("recomendacion-resultado");
    boton.disabled = true;
    try {
      var datos = await pedirJson("/api/recomendacion");
      if (!salida) {
        return;
      }
      if (datos.recomendacion) {
        var c = datos.recomendacion;
        salida.textContent =
          "Para ti: " + c.titulo_cancion + " — " + (c.artista_principal || "") +
          (c.genero_principal ? " (" + c.genero_principal + ")" : "");
      } else {
        salida.textContent = datos.mensaje || "Sin recomendacion disponible.";
      }
    } catch (error) {
      if (salida && error.message !== "Sesion expirada") {
        salida.textContent = error.message;
      }
    } finally {
      boton.disabled = false;
    }
  }

  document.addEventListener("click", function (evento) {
    var botonRecomendacion = evento.target.closest("[data-recomendacion]");
    if (botonRecomendacion) {
      evento.preventDefault();
      pedirRecomendacion(botonRecomendacion);
      return;
    }
    var botonFavorito = evento.target.closest("[data-favorito]");
    if (botonFavorito) {
      evento.preventDefault();
      alternarFavorito(botonFavorito);
      return;
    }
    var botonSeguir = evento.target.closest("[data-seguir]");
    if (botonSeguir) {
      evento.preventDefault();
      alternarSeguir(botonSeguir);
    }
  });

  document.addEventListener("change", function (evento) {
    var select = evento.target.closest("[data-calificacion]");
    if (select) {
      enviarCalificacion(select);
    }
  });
})();
