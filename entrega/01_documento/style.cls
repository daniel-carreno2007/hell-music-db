\ProvidesClass{style}[2025 UNAL]
% Clase personalizada del proyecto (UNAL). Base: article 12pt.
\LoadClass[12pt]{article}

% Codificacion y lengua
\RequirePackage[utf8]{inputenc}
\RequirePackage[T1]{fontenc}
\RequirePackage[spanish,es-noshorthands]{babel}

% Tipografia y pagina
\RequirePackage{times}
\RequirePackage[margin=2.5cm]{geometry}
\RequirePackage{setspace}

% Matematicas y utilidades
\RequirePackage{amsmath}
\RequirePackage{url}
\RequirePackage{physics}
\RequirePackage{todonotes}
\RequirePackage{pdfpages}
\RequirePackage{subfig}
\RequirePackage{longtable}
\RequirePackage{multicol}
\RequirePackage{booktabs}
\RequirePackage{float}
\RequirePackage{fancyhdr}
\RequirePackage{titlesec}
\RequirePackage{lastpage}
\RequirePackage{etoolbox}
\RequirePackage{xcolor}
\RequirePackage{graphicx}

% Bibliografia
% Nota: backend=bibtex (no biber) porque el motor local Tectonic no trae
% el ejecutable biber; con bibtex el paquete compila sin cambios de uso.
\RequirePackage[backend=bibtex,style=numeric,sorting=nyt]{biblatex}

% Enlaces (cargar al final)
\RequirePackage[hidelinks]{hyperref}

% Encabezado y pie
\pagestyle{fancy}
\fancyhf{}
\fancyfoot[C]{\thepage\ de \pageref{LastPage}}
\renewcommand{\headrulewidth}{0pt}
\renewcommand{\footrulewidth}{0pt}

% Listings: estilo 'mystyle'
\RequirePackage{listings}
\definecolor{codegreen}{rgb}{0,0.6,0}
\definecolor{codegray}{rgb}{0.5,0.5,0.5}
\definecolor{codepurple}{rgb}{0.58,0,0.82}
\definecolor{backcolour}{rgb}{0.95,0.95,0.92}
\lstdefinestyle{mystyle}{
    backgroundcolor=\color{backcolour},
    commentstyle=\color{codegreen},
    keywordstyle=\color{magenta},
    numberstyle=\tiny\color{codegray},
    stringstyle=\color{codepurple},
    basicstyle=\ttfamily\footnotesize,
    breaklines=true,
    keepspaces=true,
    numbers=left,
    numbersep=5pt,
    showspaces=false,
    showstringspaces=false,
    showtabs=false,
    tabsize=2,
    captionpos=b,
    literate=
      {á}{{\'a}}1 {é}{{\'e}}1 {í}{{\'i}}1 {ó}{{\'o}}1 {ú}{{\'u}}1
      {Á}{{\'A}}1 {É}{{\'E}}1 {Í}{{\'I}}1 {Ó}{{\'O}}1 {Ú}{{\'U}}1
      {ñ}{{\~n}}1 {Ñ}{{\~N}}1 {ü}{{\"u}}1 {Ü}{{\"U}}1
      {¡}{{!}}1 {¿}{{?}}1
}
\lstset{style=mystyle}
