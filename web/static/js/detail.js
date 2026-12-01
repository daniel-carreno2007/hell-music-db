(function () {
  "use strict";

  var audio = document.getElementById("audio");
  if (!audio) {
    return;
  }

  var botones = document.querySelectorAll(".boton-reproducir-detalle");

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

      var segundosEscuchados = Math.max(0, Math.min(0, duracion));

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
