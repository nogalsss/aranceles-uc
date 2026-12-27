// Lee en vivo los aranceles que muestra hoy la UC.
// 1. Abre https://admision.uc.cl/carreras/ en el navegador, aprieta F12 y entra a la consola.
// 2. Pega todo este archivo y aprieta Enter. Tarda cerca de un minuto.
// 3. Se descarga montos_AAAA.csv. Con ese archivo: python actualizar.py montos_AAAA.csv
// Busca el monto de cada carrera en la lista y después en su propia ficha, de a tres fichas y con pausas.
(async () => {
  const texto = nodo => (nodo?.textContent ?? '').replace(/\s+/g, ' ').trim();
  const arancel = nodo => {
    const m = texto(nodo).match(/Arancel anual\s*(\d{4})\s*[:.]?\s*\$?\s*(\d{1,3}(?:\.\d{3})+)/);
    return m ? { anio: m[1], monto: m[2].replaceAll('.', '') } : null;
  };
  const lista = new Map();
  for (const tarjeta of document.querySelectorAll('article')) {
    const ficha = tarjeta.querySelector('a[href*="/carreras/"]')?.href.match(/\/carreras\/([^/?#]+)\/?$/)?.[1];
    const grado = [...tarjeta.querySelectorAll('li')].map(texto).find(t => t.includes('Grado Académico')) ?? '';
    if (ficha) lista.set(ficha, { nombre: texto(tarjeta.querySelector('h3')), grado: grado.replace(/^.*Grado Académico:?\s*/, '').replace(/\.$/, ''), dato: arancel(tarjeta) });
  }
  if (!lista.size) return console.error('No hay carreras en esta página. Abre https://admision.uc.cl/carreras/ y pégalo de nuevo.');

  const hoy = new Date().toLocaleDateString('es-CL', { day: '2-digit', month: '2-digit', year: 'numeric' }), filas = [], fichas = [...lista.keys()];
  for (let i = 0; i < fichas.length; i += 3) {
    await Promise.all(fichas.slice(i, i + 3).map(async ficha => {
      const r = await fetch(`/carreras/${ficha}/`);
      const pagina = new DOMParser().parseFromString(await r.text(), 'text/html');
      pagina.querySelectorAll('script,style').forEach(x => x.remove());
      const { nombre, grado, dato } = lista.get(ficha), suyo = arancel(pagina.body);
      const anio = dato?.anio ?? suyo?.anio ?? '';
      filas.push([ficha, nombre, grado, anio, dato?.monto ?? '', suyo?.anio === anio ? suyo.monto : '', hoy]);
    }));
    console.log(`${Math.min(i + 3, fichas.length)} de ${fichas.length}`);
    await new Promise(seguir => setTimeout(seguir, 400));
  }

  const celda = x => /[",\n]/.test(x) ? `"${x.replaceAll('"', '""')}"` : x;
  const csv = [['ficha', 'nombre', 'grado', 'anio', 'en_lista', 'en_ficha', 'leido'], ...filas.sort((a, b) => a[0] < b[0] ? -1 : 1)].map(f => f.map(celda).join(',')).join('\n') + '\n';
  const ultimo = filas.map(f => f[3]).sort().at(-1);
  Object.assign(document.createElement('a'), { href: URL.createObjectURL(new Blob([csv], { type: 'text/csv' })), download: `montos_${ultimo}.csv` }).click();
  console.log(`Listo: ${filas.length} carreras en montos_${ultimo}.csv`);
})();
