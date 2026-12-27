// Aranceles de este año, en vivo. Se pega en la consola del navegador (F12) estando en https://admision.uc.cl/carreras/
// Lee el monto de cada carrera en la lista y después en su propia ficha, de a tres fichas y con pausas.
// Lo que muestra al final es montos_2027.csv
(async () => {
  const leer = nodo => {
    const m = nodo.textContent.replace(/\s+/g, ' ').match(/Arancel anual\s*(\d{4})\s*[:.]?\s*\$?\s*(\d{1,3}(?:\.\d{3})+)/);
    return m ? { anio: m[1], monto: m[2].replaceAll('.', '') } : null;
  };
  const lista = {};
  for (const a of document.querySelectorAll('a[href*="/carreras/"]')) {
    const ficha = a.href.match(/\/carreras\/([^/?#]+)\/?$/)?.[1];
    let tarjeta = a;
    while (ficha && tarjeta && !leer(tarjeta)) tarjeta = tarjeta.parentElement;
    if (ficha && tarjeta && tarjeta.textContent.split('Arancel anual').length === 2) lista[ficha] = leer(tarjeta);
  }
  const fichas = Object.keys(lista), hoy = new Date().toLocaleDateString('es-CL'), filas = [];
  for (let i = 0; i < fichas.length; i += 3) {
    await Promise.all(fichas.slice(i, i + 3).map(async ficha => {
      const r = await fetch(`/carreras/${ficha}/`);
      const pagina = new DOMParser().parseFromString(await r.text(), 'text/html');
      pagina.querySelectorAll('script,style').forEach(x => x.remove());
      const dato = leer(pagina.body);
      filas.push([ficha, hoy, lista[ficha].anio, lista[ficha].monto, dato?.anio === lista[ficha].anio ? dato.monto : ''].join(','));
    }));
    await new Promise(seguir => setTimeout(seguir, 400));
  }
  console.log(['carrera,leido,anio,lista,ficha', ...filas.sort()].join('\n'));
  return filas.length;
})();
