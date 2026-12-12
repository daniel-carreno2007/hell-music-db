(function () {
  "use strict";

  var audio = document.getElementById("audio");
  var vistaInicio = document.getElementById("vista-inicio");

  if (!audio || !vistaInicio) {
    return;
  }

  var vistaBuscar = document.getElementById("vista-buscar");
  var buscador = document.getElementById("buscador");
  var navInicio = document.getElementById("nav-inicio");
  var navBuscar = document.getElementById("nav-buscar");
  var estadoInicio = document.getElementById("estado-inicio");
  var estadoBusqueda = document.getElementById("estado-busqueda");
  var chipsGeneros = document.getElementById("chips-generos");
  var gridTop = document.getElementById("grid-top");
  var gridAlbumes = document.getElementById("grid-albumes");
  var gridArtistas = document.getElementById("grid-artistas");
  var listaRecientes = document.getElementById("lista-recientes");
  var resultadoPrincipal = document.getElementById("resultado-principal");
  var listaResultados = document.getElementById("lista-resultados");
  var botonHero = document.getElementById("boton-hero");
  var saludo = document.getElementById("saludo-inicio");

  var botonPlay = document.getElementById("boton-play");
  var botonAnterior = document.getElementById("boton-anterior");
  var botonSiguiente = document.getElementById("boton-siguiente");
  var progreso = document.getElementById("progreso");
  var volumen = document.getElementById("volumen");
  var tiempoActual = document.getElementById("tiempo-actual");
  var tiempoTotal = document.getElementById("tiempo-total");
  var playerPortada = document.getElementById("player-portada");
  var playerInicial = document.getElementById("player-inicial");
  var playerTitulo = document.getElementById("player-titulo");
  var playerArtista = document.getElementById("player-artista");

  var botonCola = document.getElementById("boton-cola");
  var cerrarCola = document.getElementById("cerrar-cola");
  var colaPanel = document.getElementById("cola-panel");
  var colaLista = document.getElementById("cola-lista");
  var colaVacia = document.getElementById("cola-vacia");
  var colaFondo = document.getElementById("cola-fondo");
  var toast = document.getElementById("toast");

  var MENSAJE_SESION = "Sesión expirada";

  var estado = {
    cola: [],
    indice: -1,
    cancion: null,
    origen: "RECOMENDACION",
    acumulado: 0,
    ultimoTiempo: 0,
    reproduciendo: false,
    registrada: false
  };

  var contenidoInicio = {
    top_canciones: [],
    albumes: [],
    artistas: [],
    recientes: [],
    generos: []
  };

  var temporizadorBusqueda = null;
  var temporizadorToast = null;

  var ICONOS = {
    play: '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false"><path fill="currentColor" d="M8 5.3v13.4L19 12 8 5.3z"/></svg>'
  };

  function crearIcono(nombre) {
    var contenedor = document.createElement("span");
    contenedor.className = "icono-svg";
    contenedor.innerHTML = ICONOS[nombre] || "";
    return contenedor;
  }

  function formatearDuracion(segundos) {
    var total = Math.max(0, Math.floor(Number(segundos) || 0));
    var minutos = Math.floor(total / 60);
    var resto = total % 60;
    return minutos + ":" + String(resto).padStart(2, "0");
  }

  function claseGradiente(identificador) {
    var numero = Math.abs(Number(identificador) || 0);
    return "gradiente-" + (numero % 8);
  }

  function crearPortada(identificador, texto, clases, urlImagen) {
    var portada = document.createElement("div");
    portada.className = "portada " + claseGradiente(identificador) + (clases ? " " + clases : "");
    portada.setAttribute("aria-hidden", "true");

    var inicial = document.createElement("span");
    inicial.className = "portada-inicial";
    var limpio = String(texto || "?").trim();
    inicial.textContent = limpio.charAt(0).toUpperCase() || "?";
    portada.appendChild(inicial);

    if (urlImagen) {
      var imagen = document.createElement("img");
      imagen.className = "portada-imagen";
      imagen.src = urlImagen;
      imagen.alt = "";
      imagen.loading = "lazy";
      imagen.addEventListener("error", function () {
        imagen.remove();
      });
      portada.appendChild(imagen);
    }

    return portada;
  }

  function crearEnlace(href, texto, clase, etiquetaAria) {
    var enlace = document.createElement("a");
    enlace.href = href;
    enlace.className = clase || "";
    enlace.textContent = texto;
    if (etiquetaAria) {
      enlace.setAttribute("aria-label", etiquetaAria);
    }
    return enlace;
  }

  // Envuelve una portada en un enlace real sin meter botones dentro del <a>:
  // el boton de play queda como hermano en una envoltura .tarjeta-portada.
  function envolverPortadaEnlace(portada, href, etiquetaAria) {
    if (!href) {
      return portada;
    }
    var enlace = document.createElement("a");
    enlace.href = href;
    enlace.className = "portada-enlace";
    if (etiquetaAria) {
      enlace.setAttribute("aria-label", etiquetaAria);
    }
    enlace.appendChild(portada);
    return enlace;
  }

  function hrefAlbum(cancion) {
    return cancion && cancion.id_album ? "/album/" + cancion.id_album : null;
  }

  function hrefArtista(cancion) {
    return cancion && cancion.id_artista
      ? "/artista/" + cancion.id_artista
      : null;
  }

  function crearBotonFavorito(cancion) {
    var activa = Boolean(cancion.es_favorita || cancion.es_favorito);
    var boton = document.createElement("button");
    boton.type = "button";
    boton.className = "boton-favorito" + (activa ? " activo" : "");
    boton.setAttribute("data-favorito", "");
    boton.setAttribute("data-id-cancion", String(cancion.id_cancion));
    boton.setAttribute("aria-pressed", String(activa));
    boton.setAttribute("aria-label", "Me gusta " + cancion.titulo_cancion);
    boton.textContent = "♥";
    return boton;
  }

  function crearMensaje(texto) {
    var mensaje = document.createElement("p");
    mensaje.className = "mensaje-vacio";
    mensaje.textContent = texto;
    return mensaje;
  }

  function crearMensajeLista(texto) {
    var mensaje = document.createElement("li");
    mensaje.className = "mensaje-vacio";
    mensaje.textContent = texto;
    return mensaje;
  }

  async function pedirJson(url, opciones) {
    var respuesta = await fetch(url, opciones);

    if (respuesta.status === 401) {
      window.location.href = "/login";
      throw new Error(MENSAJE_SESION);
    }

    if (!respuesta.ok) {
      var mensaje = "No se pudo completar la solicitud.";
      try {
        var datos = await respuesta.json();
        if (datos && datos.error) {
          mensaje = datos.error;
        }
      } catch (error) {
        mensaje = "No se pudo completar la solicitud.";
      }
      throw new Error(mensaje);
    }

    return respuesta.json();
  }

  function crearBotonPlay(cancion, cola, indice, origen, clase) {
    var boton = document.createElement("button");
    boton.type = "button";
    boton.className = clase;
    boton.setAttribute("aria-label", "Reproducir " + cancion.titulo_cancion);
    boton.appendChild(crearIcono("play"));
    boton.addEventListener("click", function (evento) {
      evento.preventDefault();
      evento.stopPropagation();
      reproducir(cancion, cola, indice, origen);
    });
    return boton;
  }

  function crearTarjetaCancion(cancion, indice, cola, origen) {
    var tarjeta = document.createElement("article");
    tarjeta.className = "tarjeta-media";
    tarjeta.dataset.idCancion = String(cancion.id_cancion);

    var hrefAlbumCancion = hrefAlbum(cancion);
    var portada = crearPortada(cancion.id_cancion, cancion.titulo_cancion, "portada-tarjeta", cancion.portada_url);
    var envolturaPortada = document.createElement("div");
    envolturaPortada.className = "tarjeta-portada";
    envolturaPortada.appendChild(
      envolverPortadaEnlace(
        portada,
        hrefAlbumCancion,
        hrefAlbumCancion ? "Ver álbum " + (cancion.titulo_album || cancion.titulo_cancion) : null
      )
    );
    envolturaPortada.appendChild(
      crearBotonPlay(cancion, cola, indice, origen, "boton-play-tarjeta")
    );

    var titulo = document.createElement("h3");
    titulo.className = "tarjeta-titulo";
    // Titulo de la cancion (sin ruta de detalle): texto plano. La portada
    // enlaza al album y el artista, mas abajo, al artista.
    titulo.textContent = cancion.titulo_cancion;
    if (cancion.es_explicita) {
      var insignia = document.createElement("span");
      insignia.className = "insignia-e";
      insignia.textContent = "E";
      insignia.title = "Contenido explícito";
      titulo.appendChild(insignia);
    }

    var artista = document.createElement("p");
    artista.className = "tarjeta-subtitulo";
    var hrefArtistaCancion = hrefArtista(cancion);
    var nombreArtista = cancion.artista_principal || "Artista desconocido";
    if (hrefArtistaCancion) {
      artista.appendChild(
        crearEnlace(hrefArtistaCancion, nombreArtista, "enlace-artista", "Ver artista " + nombreArtista)
      );
    } else {
      artista.textContent = nombreArtista;
    }

    var acciones = document.createElement("div");
    acciones.className = "tarjeta-acciones";
    acciones.appendChild(crearBotonFavorito(cancion));
    if (cancion.genero_principal) {
      var genero = document.createElement("span");
      genero.className = "tarjeta-genero";
      genero.textContent = cancion.genero_principal;
      acciones.appendChild(genero);
    }
    if (cancion.puntaje_promedio !== null && cancion.puntaje_promedio !== undefined) {
      var puntaje = document.createElement("span");
      puntaje.className = "tarjeta-puntaje";
      puntaje.textContent =
        "★ " + Number(cancion.puntaje_promedio).toFixed(1) +
        " (" + (cancion.total_calificaciones || 0) + ")";
      acciones.appendChild(puntaje);
    }

    tarjeta.append(envolturaPortada, titulo, artista, acciones);
    return tarjeta;
  }

  function crearFilaCancion(cancion, indice, cola, origen) {
    var fila = document.createElement("li");
    fila.className = "fila-cancion";
    fila.dataset.idCancion = String(cancion.id_cancion);

    var hrefAlbumCancion = hrefAlbum(cancion);
    var portada = crearPortada(cancion.id_cancion, cancion.titulo_cancion, "portada-mini", cancion.portada_url);

    var info = document.createElement("div");
    info.className = "fila-info";

    var titulo = document.createElement("p");
    titulo.className = "fila-titulo";
    titulo.textContent = cancion.titulo_cancion;
    if (cancion.es_explicita) {
      var insignia = document.createElement("span");
      insignia.className = "insignia-e";
      insignia.textContent = "E";
      insignia.title = "Contenido explícito";
      titulo.appendChild(insignia);
    }

    var artista = document.createElement("p");
    artista.className = "fila-artista";
    var nombreArtista = cancion.artista_principal || "Artista desconocido";
    var hrefArtistaCancion = hrefArtista(cancion);
    if (hrefArtistaCancion) {
      artista.appendChild(
        crearEnlace(hrefArtistaCancion, nombreArtista, "enlace-artista", "Ver artista " + nombreArtista)
      );
    } else {
      artista.appendChild(document.createTextNode(nombreArtista));
    }
    if (cancion.genero_principal) {
      artista.appendChild(document.createTextNode(" · " + cancion.genero_principal));
    }

    var widget = document.createElement("div");
    widget.className = "calificacion-widget";
    widget.appendChild(crearBotonFavorito(cancion));
    if (cancion.puntaje_promedio !== null && cancion.puntaje_promedio !== undefined) {
      var puntaje = document.createElement("span");
      puntaje.className = "fila-puntaje";
      puntaje.textContent =
        "★ " + Number(cancion.puntaje_promedio).toFixed(1) +
        " (" + (cancion.total_calificaciones || 0) + ")";
      widget.appendChild(puntaje);
    }
    var mensajeSocial = document.createElement("p");
    mensajeSocial.className = "calificacion-mensaje";
    mensajeSocial.setAttribute("data-calificacion-mensaje", "");
    mensajeSocial.setAttribute("role", "status");
    widget.appendChild(mensajeSocial);

    info.append(titulo, artista, widget);

    var album = document.createElement("span");
    album.className = "fila-album";
    if (hrefAlbumCancion) {
      album.appendChild(
        crearEnlace(
          hrefAlbumCancion,
          cancion.titulo_album || "Sencillo",
          "enlace-album",
          "Ver álbum " + (cancion.titulo_album || cancion.titulo_cancion)
        )
      );
    } else {
      album.textContent = cancion.titulo_album || "Sencillo";
    }

    var duracion = document.createElement("span");
    duracion.className = "fila-duracion";
    duracion.textContent = formatearDuracion(cancion.duracion_segundos);

    var boton = crearBotonPlay(cancion, cola, indice, origen, "boton-fila");

    var portadaNodo = envolverPortadaEnlace(
      portada,
      hrefAlbumCancion,
      hrefAlbumCancion ? "Ver álbum " + (cancion.titulo_album || cancion.titulo_cancion) : null
    );
    fila.append(portadaNodo, info, album, duracion, boton);
    return fila;
  }

  function renderGeneros(generos) {
    if (!chipsGeneros) {
      return;
    }
    chipsGeneros.replaceChildren();

    (generos || []).forEach(function (genero) {
      var chip = document.createElement("button");
      chip.type = "button";
      chip.className = "chip-genero";
      chip.textContent =
        genero.nombre_genero + " (" + (genero.total_canciones || 0) + ")";
      chip.setAttribute("data-genero-nombre", genero.nombre_genero);
      chip.addEventListener("click", function () {
        if (buscador) {
          buscador.value = genero.nombre_genero;
        }
        mostrarVistaBuscar();
        buscar(genero.nombre_genero);
      });
      chipsGeneros.appendChild(chip);
    });
  }

  function renderTop(canciones) {
    gridTop.replaceChildren();

    if (!canciones.length) {
      gridTop.appendChild(crearMensaje("Todavía no hay canciones en el catálogo."));
      return;
    }

    var fragmento = document.createDocumentFragment();
    canciones.forEach(function (cancion, indice) {
      fragmento.appendChild(crearTarjetaCancion(cancion, indice, canciones, "RECOMENDACION"));
    });
    gridTop.appendChild(fragmento);
  }

  function renderAlbumes(albumes) {
    gridAlbumes.replaceChildren();

    if (!albumes.length) {
      gridAlbumes.appendChild(crearMensaje("Todavía no hay álbumes disponibles."));
      return;
    }

    var fragmento = document.createDocumentFragment();
    albumes.forEach(function (album) {
      var tarjeta = document.createElement("article");
      tarjeta.className = "tarjeta-media";

      var hrefAlbumActual = album.id_album ? "/album/" + album.id_album : null;
      var portada = crearPortada(album.id_album, album.titulo_album, "portada-tarjeta", album.portada_url);
      var envolturaPortada = document.createElement("div");
      envolturaPortada.className = "tarjeta-portada";
      envolturaPortada.appendChild(
        envolverPortadaEnlace(
          portada,
          hrefAlbumActual,
          hrefAlbumActual ? "Ver álbum " + album.titulo_album : null
        )
      );

      var titulo = document.createElement("h3");
      titulo.className = "tarjeta-titulo";
      if (hrefAlbumActual) {
        titulo.appendChild(
          crearEnlace(hrefAlbumActual, album.titulo_album, "enlace-tarjeta-titulo", "Ver álbum " + album.titulo_album)
        );
      } else {
        titulo.textContent = album.titulo_album;
      }

      var meta = document.createElement("p");
      meta.className = "tarjeta-subtitulo";
      var nombreArtista = album.nombre_artistico || "Artista desconocido";
      if (album.id_artista) {
        meta.appendChild(
          crearEnlace("/artista/" + album.id_artista, nombreArtista, "enlace-artista", "Ver artista " + nombreArtista)
        );
      } else {
        meta.appendChild(document.createTextNode(nombreArtista));
      }
      meta.appendChild(document.createTextNode(" · " + (album.anio_lanzamiento || "s/f")));

      tarjeta.append(envolturaPortada, titulo, meta);
      fragmento.appendChild(tarjeta);
    });
    gridAlbumes.appendChild(fragmento);
  }

  function renderArtistas(artistas) {
    gridArtistas.replaceChildren();

    if (!artistas.length) {
      gridArtistas.appendChild(crearMensaje("Todavía no hay artistas registrados."));
      return;
    }

    var fragmento = document.createDocumentFragment();
    artistas.forEach(function (artista) {
      var tarjeta = document.createElement("article");
      tarjeta.className = "tarjeta-media tarjeta-artista";

      var hrefArtistaActual = artista.id_usuario
        ? "/artista/" + artista.id_usuario
        : null;
      var portada = crearPortada(
        artista.id_usuario,
        artista.nombre_artistico,
        "portada-tarjeta portada-circular",
        artista.foto_url
      );
      var envolturaPortada = document.createElement("div");
      envolturaPortada.className = "tarjeta-portada";
      envolturaPortada.appendChild(
        envolverPortadaEnlace(
          portada,
          hrefArtistaActual,
          hrefArtistaActual ? "Ver artista " + artista.nombre_artistico : null
        )
      );

      var titulo = document.createElement("h3");
      titulo.className = "tarjeta-titulo";
      if (hrefArtistaActual) {
        titulo.appendChild(
          crearEnlace(hrefArtistaActual, artista.nombre_artistico, "enlace-tarjeta-titulo", "Ver artista " + artista.nombre_artistico)
        );
      } else {
        titulo.textContent = artista.nombre_artistico;
      }

      var meta = document.createElement("p");
      meta.className = "tarjeta-subtitulo";
      meta.textContent = artista.tipo_artista || "Artista";
      if (artista.pais_origen) {
        meta.textContent += " · " + artista.pais_origen;
      }

      tarjeta.append(envolturaPortada, titulo, meta);
      fragmento.appendChild(tarjeta);
    });
    gridArtistas.appendChild(fragmento);
  }

  function renderRecientes(canciones) {
    listaRecientes.replaceChildren();

    if (!canciones.length) {
      listaRecientes.appendChild(
        crearMensajeLista("Todavía no has escuchado nada. Reproduce una canción para verla aquí.")
      );
      return;
    }

    var fragmento = document.createDocumentFragment();
    canciones.forEach(function (cancion, indice) {
      fragmento.appendChild(crearFilaCancion(cancion, indice, canciones, "RECOMENDACION"));
    });
    listaRecientes.appendChild(fragmento);
  }

  function renderResultados(canciones) {
    resultadoPrincipal.replaceChildren();
    listaResultados.replaceChildren();

    if (!canciones.length) {
      resultadoPrincipal.hidden = true;
      estadoBusqueda.dataset.estado = "vacio";
      estadoBusqueda.textContent = "No se encontraron canciones para esa búsqueda.";
      return;
    }

    estadoBusqueda.dataset.estado = "ok";
    estadoBusqueda.textContent = canciones.length === 1
      ? "1 resultado"
      : canciones.length + " resultados";

    var principal = canciones[0];
    var hrefAlbumPrincipal = hrefAlbum(principal);
    var portada = crearPortada(principal.id_cancion, principal.titulo_cancion, "portada-resultado", principal.portada_url);
    var portadaNodo = envolverPortadaEnlace(
      portada,
      hrefAlbumPrincipal,
      hrefAlbumPrincipal ? "Ver álbum " + (principal.titulo_album || principal.titulo_cancion) : null
    );

    var info = document.createElement("div");
    info.className = "resultado-info";

    var etiqueta = document.createElement("p");
    etiqueta.className = "resultado-etiqueta";
    etiqueta.textContent = "Resultado principal";

    var titulo = document.createElement("h2");
    titulo.className = "resultado-titulo";
    titulo.textContent = principal.titulo_cancion;

    var meta = document.createElement("p");
    meta.className = "resultado-meta";
    var nombreArtistaPrincipal = principal.artista_principal || "Artista desconocido";
    var hrefArtistaPrincipal = hrefArtista(principal);
    if (hrefArtistaPrincipal) {
      meta.appendChild(
        crearEnlace(hrefArtistaPrincipal, nombreArtistaPrincipal, "enlace-artista", "Ver artista " + nombreArtistaPrincipal)
      );
    } else {
      meta.appendChild(document.createTextNode(nombreArtistaPrincipal));
    }
    meta.appendChild(document.createTextNode(" · "));
    if (hrefAlbumPrincipal) {
      meta.appendChild(
        crearEnlace(
          hrefAlbumPrincipal,
          principal.titulo_album || "Sencillo",
          "enlace-album",
          "Ver álbum " + (principal.titulo_album || principal.titulo_cancion)
        )
      );
    } else {
      meta.appendChild(document.createTextNode(principal.titulo_album || "Sencillo"));
    }
    meta.appendChild(document.createTextNode(" · " + (principal.anio_lanzamiento || "s/f")));
    if (principal.genero_principal) {
      meta.appendChild(document.createTextNode(" · " + principal.genero_principal));
    }

    var boton = document.createElement("button");
    boton.type = "button";
    boton.className = "boton-acento boton-resultado";
    boton.setAttribute("aria-label", "Reproducir " + principal.titulo_cancion);
    boton.appendChild(crearIcono("play"));
    var textoBoton = document.createElement("span");
    textoBoton.textContent = "Reproducir";
    boton.appendChild(textoBoton);
    boton.addEventListener("click", function () {
      reproducir(principal, canciones, 0, "BUSQUEDA");
    });

    info.append(etiqueta, titulo, meta, boton);
    resultadoPrincipal.append(portadaNodo, info);
    resultadoPrincipal.hidden = false;

    var fragmento = document.createDocumentFragment();
    canciones.forEach(function (cancion, indice) {
      fragmento.appendChild(crearFilaCancion(cancion, indice, canciones, "BUSQUEDA"));
    });
    listaResultados.appendChild(fragmento);
  }

  async function buscar(texto) {
    estadoBusqueda.dataset.estado = "cargando";
    estadoBusqueda.textContent = "Buscando…";
    resultadoPrincipal.hidden = true;
    listaResultados.replaceChildren();

    try {
      var canciones = await pedirJson("/api/canciones?q=" + encodeURIComponent(texto));
      if (buscador.value.trim() !== texto) {
        return;
      }
      renderResultados(Array.isArray(canciones) ? canciones : []);
    } catch (error) {
      if (error.message === MENSAJE_SESION) {
        return;
      }
      resultadoPrincipal.hidden = true;
      listaResultados.replaceChildren();
      estadoBusqueda.dataset.estado = "error";
      estadoBusqueda.textContent = "No se pudo buscar: " + error.message;
    }
  }

  function actualizarNav(vista) {
    if (navInicio) {
      navInicio.classList.toggle("activo", vista === "inicio");
      if (vista === "inicio") {
        navInicio.setAttribute("aria-current", "page");
      } else {
        navInicio.removeAttribute("aria-current");
      }
    }
    if (navBuscar) {
      navBuscar.classList.toggle("activo", vista === "buscar");
      navBuscar.setAttribute("aria-pressed", String(vista === "buscar"));
    }
  }

  function mostrarVistaInicio() {
    vistaInicio.hidden = false;
    if (vistaBuscar) {
      vistaBuscar.hidden = true;
    }
    actualizarNav("inicio");
  }

  function mostrarVistaBuscar() {
    vistaInicio.hidden = true;
    if (vistaBuscar) {
      vistaBuscar.hidden = false;
    }
    actualizarNav("buscar");
  }

  function pintarRango(input) {
    if (!input) {
      return;
    }
    var minimo = Number(input.min) || 0;
    var maximo = Number(input.max) || 100;
    var valor = Number(input.value) || 0;
    var porcentaje = maximo > minimo ? ((valor - minimo) / (maximo - minimo)) * 100 : 0;
    input.style.setProperty("--progreso", porcentaje + "%");
  }

  function actualizarProgreso() {
    var duracion = audio.duration;
    var actual = audio.currentTime || 0;

    if (tiempoActual) {
      tiempoActual.textContent = formatearDuracion(actual);
    }

    if (Number.isFinite(duracion) && duracion > 0) {
      progreso.value = String(Math.min(100, Math.max(0, (actual / duracion) * 100)));
      progreso.disabled = false;
      if (tiempoTotal) {
        tiempoTotal.textContent = formatearDuracion(duracion);
      }
    } else {
      progreso.value = "0";
      progreso.disabled = true;
      if (tiempoTotal) {
        tiempoTotal.textContent = estado.cancion
          ? formatearDuracion(estado.cancion.duracion_segundos)
          : "0:00";
      }
    }

    pintarRango(progreso);
  }

  function actualizarPlayer() {
    if (!estado.cancion) {
      playerTitulo.textContent = "Sin reproducción";
      playerArtista.textContent = "Elige una canción para empezar";
      playerInicial.textContent = "♪";
      playerPortada.className = "portada portada-player gradiente-0";
      return;
    }

    playerTitulo.textContent = estado.cancion.titulo_cancion;
    var nombreArtistaPlayer = estado.cancion.artista_principal || "Artista desconocido";
    playerArtista.replaceChildren();
    if (estado.cancion.id_artista) {
      playerArtista.appendChild(
        crearEnlace(
          "/artista/" + estado.cancion.id_artista,
          nombreArtistaPlayer,
          "enlace-artista enlace-player",
          "Ver artista " + nombreArtistaPlayer
        )
      );
    } else {
      playerArtista.textContent = nombreArtistaPlayer;
    }
    playerInicial.textContent = String(estado.cancion.titulo_cancion || "?")
      .trim()
      .charAt(0)
      .toUpperCase() || "?";
    playerPortada.className = "portada portada-player " + claseGradiente(estado.cancion.id_cancion);
  }

  function resaltarCancionActiva() {
    var identificador = estado.cancion ? String(estado.cancion.id_cancion) : "";

    document.querySelectorAll("[data-id-cancion]").forEach(function (elemento) {
      var activa = identificador !== "" &&
        elemento.getAttribute("data-id-cancion") === identificador;
      elemento.classList.toggle("en-reproduccion", activa);
    });

    if (colaLista) {
      colaLista.querySelectorAll(".cola-item").forEach(function (item, indice) {
        item.classList.toggle("activa", indice === estado.indice);
      });
    }
  }

  function renderCola() {
    if (!colaLista) {
      return;
    }

    colaLista.replaceChildren();

    if (!estado.cola.length) {
      if (colaVacia) {
        colaVacia.hidden = false;
      }
      return;
    }

    if (colaVacia) {
      colaVacia.hidden = true;
    }

    var fragmento = document.createDocumentFragment();

    estado.cola.forEach(function (cancion, indice) {
      var item = document.createElement("li");
      item.className = "cola-item";
      if (indice === estado.indice) {
        item.classList.add("activa");
      }

      var boton = document.createElement("button");
      boton.type = "button";
      boton.className = "cola-boton";
      boton.setAttribute(
        "aria-label",
        "Reproducir " + cancion.titulo_cancion + " de " +
          (cancion.artista_principal || "artista desconocido")
      );

      var portada = crearPortada(cancion.id_cancion, cancion.titulo_cancion, "portada-mini");

      var info = document.createElement("span");
      info.className = "cola-info";

      var titulo = document.createElement("span");
      titulo.className = "cola-titulo";
      titulo.textContent = cancion.titulo_cancion;

      var artista = document.createElement("span");
      artista.className = "cola-artista";
      artista.textContent = cancion.artista_principal || "Artista desconocido";

      info.append(titulo, artista);

      var duracion = document.createElement("span");
      duracion.className = "cola-duracion";
      duracion.textContent = formatearDuracion(cancion.duracion_segundos);

      boton.append(portada, info, duracion);
      boton.addEventListener("click", function () {
        reproducir(cancion, estado.cola.slice(), indice, estado.origen);
      });

      item.appendChild(boton);
      fragmento.appendChild(item);
    });

    colaLista.appendChild(fragmento);
  }

  function mostrarToast(mensaje) {
    if (!toast) {
      return;
    }
    toast.textContent = mensaje;
    toast.hidden = false;
    clearTimeout(temporizadorToast);
    temporizadorToast = setTimeout(function () {
      toast.hidden = true;
    }, 4000);
  }

  async function registrarReproduccion() {
    if (!estado.cancion || estado.registrada) {
      return;
    }

    var segundos = Math.floor(estado.acumulado);
    if (segundos < 3) {
      return;
    }

    estado.registrada = true;

    var cancion = estado.cancion;
    var origen = estado.origen;
    var limite = Math.min(Number(cancion.duracion_segundos) || 86400, 86400);
    var enviados = Math.max(0, Math.min(segundos, limite));

    try {
      await pedirJson("/api/reproduccion", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id_cancion: cancion.id_cancion,
          segundos_escuchados: enviados,
          origen: origen
        })
      });
    } catch (error) {
      if (error.message !== MENSAJE_SESION) {
        console.error("No se pudo registrar la reproducción:", error);
      }
    }
  }

  function reproducir(cancion, cola, indice, origen) {
    if (!cancion) {
      return;
    }

    registrarReproduccion();

    estado.cola = Array.isArray(cola) ? cola.slice() : [cancion];
    estado.indice = indice;
    estado.cancion = cancion;
    estado.origen = origen;
    estado.acumulado = 0;
    estado.ultimoTiempo = 0;
    estado.reproduciendo = false;
    estado.registrada = false;

    audio.src = cancion.ruta_archivo_audio;
    audio.currentTime = 0;

    actualizarPlayer();
    renderCola();
    resaltarCancionActiva();

    var intento = audio.play();
    if (intento && typeof intento.catch === "function") {
      intento.catch(function () {
        mostrarToast("No se pudo reproducir este audio.");
      });
    }
  }

  function alternarReproduccion() {
    if (!estado.cancion) {
      if (contenidoInicio.top_canciones.length) {
        reproducir(
          contenidoInicio.top_canciones[0],
          contenidoInicio.top_canciones,
          0,
          "RECOMENDACION"
        );
      }
      return;
    }

    if (audio.paused) {
      var intento = audio.play();
      if (intento && typeof intento.catch === "function") {
        intento.catch(function () {
          mostrarToast("No se pudo reproducir este audio.");
        });
      }
    } else {
      audio.pause();
    }
  }

  function cancionAnterior() {
    if (!estado.cancion) {
      return;
    }

    if (audio.currentTime > 3) {
      audio.currentTime = 0;
      actualizarProgreso();
      return;
    }

    if (estado.indice > 0) {
      reproducir(estado.cola[estado.indice - 1], estado.cola, estado.indice - 1, estado.origen);
    } else {
      audio.currentTime = 0;
      actualizarProgreso();
    }
  }

  function cancionSiguiente() {
    if (!estado.cancion) {
      return;
    }

    if (estado.indice >= 0 && estado.indice < estado.cola.length - 1) {
      reproducir(estado.cola[estado.indice + 1], estado.cola, estado.indice + 1, estado.origen);
    }
  }

  function abrirCola(abrir, enfocar) {
    if (!colaPanel || !botonCola) {
      return;
    }

    var estaAbierta = colaPanel.classList.contains("abierta");
    var abierta = typeof abrir === "boolean" ? abrir : !estaAbierta;

    colaPanel.classList.toggle("abierta", abierta);
    colaPanel.setAttribute("aria-hidden", String(!abierta));
    botonCola.setAttribute("aria-expanded", String(abierta));

    if (colaFondo) {
      colaFondo.hidden = !abierta;
    }

    if (enfocar !== false) {
      if (abierta && cerrarCola) {
        cerrarCola.focus();
      } else if (!abierta) {
        botonCola.focus();
      }
    }
  }

  function actualizarSaludo() {
    if (!saludo) {
      return;
    }

    var hora = new Date().getHours();
    if (hora >= 5 && hora < 12) {
      saludo.textContent = "Buenos días";
    } else if (hora >= 12 && hora < 19) {
      saludo.textContent = "Buenas tardes";
    } else {
      saludo.textContent = "Buenas noches";
    }
  }

  async function cargarInicio() {
    if (estadoInicio) {
      estadoInicio.dataset.estado = "cargando";
      estadoInicio.textContent = "Cargando tu música…";
    }

    try {
      var datos = await pedirJson("/api/inicio");

      contenidoInicio = {
        top_canciones: Array.isArray(datos.top_canciones) ? datos.top_canciones : [],
        albumes: Array.isArray(datos.albumes) ? datos.albumes : [],
        artistas: Array.isArray(datos.artistas) ? datos.artistas : [],
        recientes: Array.isArray(datos.recientes) ? datos.recientes : [],
        generos: Array.isArray(datos.generos) ? datos.generos : []
      };

      renderGeneros(contenidoInicio.generos);
      renderTop(contenidoInicio.top_canciones);
      renderAlbumes(contenidoInicio.albumes);
      renderArtistas(contenidoInicio.artistas);
      renderRecientes(contenidoInicio.recientes);

      if (estadoInicio) {
        estadoInicio.dataset.estado = "ok";
        estadoInicio.textContent = "";
      }

      if (botonHero) {
        botonHero.disabled = contenidoInicio.top_canciones.length === 0;
      }
    } catch (error) {
      if (error.message === MENSAJE_SESION) {
        return;
      }
      if (estadoInicio) {
        estadoInicio.dataset.estado = "error";
        estadoInicio.textContent = "No se pudo cargar el inicio: " + error.message;
      }
    }
  }

  if (buscador) {
    buscador.addEventListener("input", function () {
      var texto = buscador.value.trim();
      clearTimeout(temporizadorBusqueda);

      if (!texto) {
        mostrarVistaInicio();
        estadoBusqueda.textContent = "";
        estadoBusqueda.dataset.estado = "";
        resultadoPrincipal.hidden = true;
        listaResultados.replaceChildren();
        return;
      }

      mostrarVistaBuscar();
      estadoBusqueda.dataset.estado = "cargando";
      estadoBusqueda.textContent = "Buscando…";
      temporizadorBusqueda = setTimeout(function () {
        buscar(texto);
      }, 300);
    });

    buscador.addEventListener("keydown", function (evento) {
      if (evento.key !== "Enter") {
        return;
      }
      evento.preventDefault();
      clearTimeout(temporizadorBusqueda);
      var texto = buscador.value.trim();
      if (texto) {
        buscar(texto);
      } else {
        mostrarVistaInicio();
      }
    });
  }

  if (navInicio) {
    navInicio.addEventListener("click", function (evento) {
      evento.preventDefault();
      clearTimeout(temporizadorBusqueda);
      if (buscador) {
        buscador.value = "";
      }
      mostrarVistaInicio();
    });
  }

  if (navBuscar) {
    navBuscar.addEventListener("click", function () {
      mostrarVistaBuscar();
      if (buscador) {
        buscador.focus();
        if (!buscador.value.trim()) {
          estadoBusqueda.dataset.estado = "";
          estadoBusqueda.textContent = "Escribe un título, artista o álbum para empezar.";
          resultadoPrincipal.hidden = true;
          listaResultados.replaceChildren();
        }
      }
    });
  }

  if (botonHero) {
    botonHero.addEventListener("click", function () {
      if (contenidoInicio.top_canciones.length) {
        reproducir(
          contenidoInicio.top_canciones[0],
          contenidoInicio.top_canciones,
          0,
          "RECOMENDACION"
        );
      }
    });
  }

  if (botonPlay) {
    botonPlay.addEventListener("click", alternarReproduccion);
  }

  if (botonAnterior) {
    botonAnterior.addEventListener("click", cancionAnterior);
  }

  if (botonSiguiente) {
    botonSiguiente.addEventListener("click", cancionSiguiente);
  }

  if (progreso) {
    progreso.addEventListener("input", function () {
      var duracion = audio.duration;
      if (!Number.isFinite(duracion) || duracion <= 0) {
        return;
      }
      audio.currentTime = (Number(progreso.value) / 100) * duracion;
      if (tiempoActual) {
        tiempoActual.textContent = formatearDuracion(audio.currentTime);
      }
      pintarRango(progreso);
    });
  }

  if (volumen) {
    volumen.addEventListener("input", function () {
      audio.volume = Math.min(1, Math.max(0, Number(volumen.value)));
      pintarRango(volumen);
    });
  }

  if (botonCola) {
    botonCola.addEventListener("click", function () {
      abrirCola();
    });
  }

  if (cerrarCola) {
    cerrarCola.addEventListener("click", function () {
      abrirCola(false);
    });
  }

  if (colaFondo) {
    colaFondo.addEventListener("click", function () {
      abrirCola(false);
    });
  }

  document.addEventListener("keydown", function (evento) {
    if (evento.key === "Escape" && colaPanel && colaPanel.classList.contains("abierta")) {
      abrirCola(false);
    }
  });

  audio.addEventListener("play", function () {
    estado.reproduciendo = true;
    estado.ultimoTiempo = audio.currentTime;
    document.body.classList.add("esta-reproduciendo");
    if (botonPlay) {
      botonPlay.setAttribute("aria-label", "Pausar");
    }
  });

  audio.addEventListener("pause", function () {
    estado.reproduciendo = false;
    document.body.classList.remove("esta-reproduciendo");
    if (botonPlay) {
      botonPlay.setAttribute("aria-label", "Reproducir");
    }
    registrarReproduccion();
  });

  audio.addEventListener("timeupdate", function () {
    if (estado.reproduciendo) {
      var delta = audio.currentTime - estado.ultimoTiempo;
      if (delta > 0 && delta < 2) {
        estado.acumulado += delta;
      }
    }
    estado.ultimoTiempo = audio.currentTime;
    actualizarProgreso();
  });

  audio.addEventListener("loadedmetadata", actualizarProgreso);
  audio.addEventListener("durationchange", actualizarProgreso);

  audio.addEventListener("ended", function () {
    estado.reproduciendo = false;
    document.body.classList.remove("esta-reproduciendo");
    if (botonPlay) {
      botonPlay.setAttribute("aria-label", "Reproducir");
    }
    registrarReproduccion();

    if (estado.indice >= 0 && estado.indice < estado.cola.length - 1) {
      reproducir(estado.cola[estado.indice + 1], estado.cola, estado.indice + 1, estado.origen);
    }
  });

  audio.addEventListener("error", function () {
    if (estado.cancion) {
      mostrarToast("No se pudo cargar el audio de esta canción.");
    }
  });

  audio.volume = volumen ? Math.min(1, Math.max(0, Number(volumen.value))) : 0.8;

  actualizarSaludo();
  renderCola();
  actualizarProgreso();
  pintarRango(volumen);
  cargarInicio();
})();
