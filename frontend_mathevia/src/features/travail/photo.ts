// Photo de copie : réduite et convertie en JPEG dans le navigateur avant l'envoi. Redessiner
// l'image retire aussi ses métadonnées (position GPS, appareil).
const COTE_MAX = 2000
const OCTETS_MAX = 900 * 1024
const ESSAIS = [
  { cote: COTE_MAX, qualite: 0.82 },
  { cote: 1800, qualite: 0.7 },
  { cote: 1500, qualite: 0.6 },
  { cote: 1200, qualite: 0.5 },
]

/** Dimensions réduites pour que le plus grand côté ne dépasse pas `cote`, sans jamais agrandir. */
export function dimensions(largeur: number, hauteur: number, cote: number) {
  const facteur = Math.min(1, cote / Math.max(largeur, hauteur))
  return { largeur: Math.round(largeur * facteur), hauteur: Math.round(hauteur * facteur) }
}

export async function preparerPhoto(fichier: File): Promise<Blob> {
  let image: ImageBitmap
  try {
    image = await createImageBitmap(fichier, { imageOrientation: 'from-image' })
  } catch {
    throw new Error(`« ${fichier.name} » n’est pas une image lisible. Prenez une photo ou choisissez un fichier JPEG ou PNG.`)
  }
  try {
    for (const { cote, qualite } of ESSAIS) {
      const { largeur, hauteur } = dimensions(image.width, image.height, cote)
      const toile = document.createElement('canvas')
      toile.width = largeur
      toile.height = hauteur
      const dessin = toile.getContext('2d')
      if (!dessin) break
      dessin.fillStyle = '#fff' // PNG transparent : fond blanc, pas noir
      dessin.fillRect(0, 0, largeur, hauteur)
      dessin.drawImage(image, 0, 0, largeur, hauteur)
      const jpeg = await new Promise<Blob | null>((ok) => toile.toBlob(ok, 'image/jpeg', qualite))
      if (jpeg && jpeg.size <= OCTETS_MAX) return jpeg
    }
  } finally {
    image.close()
  }
  throw new Error(`« ${fichier.name} » n’a pas pu être préparée. Reprenez la photo.`)
}
