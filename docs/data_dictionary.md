# Словарь данных (после очистки)

| Поле | Тип после очистки | Смысл / единица | Допустимые значения | Правило обработки пропусков | Исходное / производное |
|------|-------------------|-----------------|---------------------|-----------------------------|------------------------|
| id | string | идентификатор товара в источнике | непустая строка, уникален | удаляем строку | исходное |
| title | string | название товара | любая непустая строка | удаляем строку | исходное |
| description | string | описание товара | любой текст / NA | оставляем NA | исходное |
| category | category | категория товара | beauty, fragrances, furniture, groceries, home-decoration, kitchen-accessories, laptops, mens-shirts, mens-shoes, mens-watches, mobile-accessories, motorcycle, skin-care, smartphones, sports-accessories, sunglasses, tablets, tops, vehicle, womens-bags, womens-dresses, womens-jewellery, womens-shoes, womens-watches | удаляем строку | исходное |
| price | float | цена товара, условные единицы API | ≥ 0 | удаляем строку | исходное |
| discountPercentage | float | скидка, % | 0…100 или NA | оставляем NA, не заменяем нулём | исходное |
| rating | float | рейтинг товара | 0…5 | удаляем строку | исходное |
| stock | float/int | остаток на складе, шт. | ≥ 0 | удаляем строку | исходное |
| brand | string | бренд товара | строка или NA | оставляем NA как «бренд не указан» | исходное |
| sku | string | артикул (SKU) | строка или NA | оставляем NA | исходное |
| weight | float | вес, единицы источника | ≥ 0 или NA | оставляем NA | исходное |
| minimumOrderQuantity | float | минимальный заказ, шт. | ≥ 0 | оставляем NA | исходное |
| warrantyInformation | string | гарантия | строка / NA | оставляем NA | исходное |
| shippingInformation | string | доставка | строка / NA | оставляем NA | исходное |
| availabilityStatus | string | статус наличия | строка / NA | оставляем NA | исходное |
| returnPolicy | string | политика возврата | строка / NA | оставляем NA | исходное |
| dimension_width | float | ширина, единицы источника | > 0 или NA | оставляем NA | **производное** из `dimensions.width` |
| dimension_height | float | высота, единицы источника | > 0 или NA | оставляем NA | **производное** из `dimensions.height` |
| dimension_depth | float | глубина, единицы источника | > 0 или NA | оставляем NA | **производное** из `dimensions.depth` |
| meta_barcode | string | штрихкод | строка / NA | оставляем NA | **производное** из `meta.barcode` |
| meta_created_at | datetime (UTC) | дата создания карточки в API | ISO timestamp / NA | оставляем NA | **производное** из `meta.createdAt` |
| meta_updated_at | datetime (UTC) | дата обновления карточки в API | ISO timestamp / NA | оставляем NA | **производное** из `meta.updatedAt` |
| reviews_count | int | число отзывов в API | ≥ 0 или NA | оставляем NA | **производное**: `len(reviews)`. Ограничение: число записей в ответе API, а не все отзывы в мире |
| images_count | int | число изображений | ≥ 0 или NA | оставляем NA | **производное**: `len(images)`. Ограничение: только то, что вернул API в снимке |
| tags | string | теги через `;` | строка / NA | оставляем NA | **производное**: склейка списка `tags` |

## Ограничения производных признаков
- `dimension_*`, `meta_*` - извлечение вложенных полей без пересчёта.
- `reviews_count`, `images_count` зависят от полноты ответа API на дату снимка.
- Если позже добавить `price_per_rating = price / (rating + 1)`, это условная
  метрика: рейтинг 0 трактуется как отсутствие отзывов.