(function () {
  "use strict";

  var audio = document.getElementById("audio");
  if (!audio) {
    return;
  }

  var botones = document.querySelectorAll(".boton-reproducir-detalle");
  var playerTitulo = document.getElementById("player-titulo");
  var playerArtista = document.getElementById("player-artista");

  function actualizarBarraReproductor(boton) {
    var titulo = boton.getAttribute("data-titulo-cancion");
    var artista = boton.getAttribute("data-artista-nombre");
    var idArtista = boton.getAttribute("data-id-artista");
    if (playerTitulo && titulo) {
      playerTitulo.textContent = titulo;
    }
    if (playerArtista && artista) {
      playerArtista.replaceChildren();
      if (idArtista) {
        var enlace = document.createElement("a");
        enlace.href = "/artista/" + idArtista;
        enlace.className = "enlace-artista enlace-player";
        enlace.textContent = artista;
        enlace.setAttribute("aria-label", "Ver artista " + artista);
        playerArtista.appendChild(enlace);
      } else {
        playerArtista.textContent = artista;
      }
    }
  }

  botones.forEach(function (boton) {
    boton.addEventListener("click", function (evento) {
      evento.stopPropagation();

      var idCancion = boton.getAttribute("data-id-cancion");
      var origen = boton.getAttribute("data-origen");
      var rutaAudio = boton.getAttribute("data-ruta-audio");
      var duracion = parseInt(boton.getAttribute("data-duracion-segundos") || "0", 10);

      if (!rutaAudio) {
        return;
      }

      if (!idCancion || !origen) {
        return;
      }

      // Inicio de reproduccion: hasta 3 s (nunca 0) para que la escucha
      // cuente como reproduccion previa habilitante de la calificacion.
      var segundosEscuchados = duracion > 0 ? Math.min(3, duracion) : 0;

      fetch("/api/reproduccion", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id_cancion: parseInt(idCancion, 10),
          segundos_escuchados: segundosEscuchados,
          origen: origen,
        }),
      })
        .then(function (respuesta) {
          if (respuesta.status === 401) {
            window.location.href = "/login";
            throw new Error("Sesion expirada");
          }
          if (!respuesta.ok) {
            throw new Error("No se pudo registrar la reproduccion");
          }
          return respuesta.json();
        })
        .then(function () {
          actualizarBarraReproductor(boton);
          audio.src = rutaAudio;
          audio.currentTime = 0;
          var intento = audio.play();
          if (intento && typeof intento.catch === "function") {
            intento.catch(function () {
              console.error("No se pudo reproducir este audio.");
            });
          }
        })
        .catch(function (error) {
          if (error.message === "Sesion expirada") {
            return;
          }
          console.error(error);
        });
    });
  });
})();
