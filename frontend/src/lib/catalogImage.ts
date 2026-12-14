// Three entries in the bundled demo catalog use the old text-only fallback graphic.
const illustrations = new Map([
  ['/static/catalog/products/ban-chai-danh-rang-dien-song-am-sonic-1.jpg', '/brush.webp'],
  ['/static/catalog/products/chao-chong-dinh-day-tu-van-da-26cm-1.jpg', '/pan.webp'],
  ['/static/catalog/products/sua-rua-mat-diu-nhe-ph-5-5-khong-kho-cang-2.jpg', '/cleanser.webp'],
]);

export function catalogImage(url: string) {
  return illustrations.get(url) ?? url;
}
