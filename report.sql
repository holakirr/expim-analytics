-- Сначала сворачиваем обе связи 1:N до одной строки на продажу.
WITH costs AS (
 SELECT a.sale, sum(a.qty*r.price) AS cost
 FROM allocation a JOIN receipt r ON r.id=a.receipt GROUP BY a.sale
), fees AS (
 SELECT sale, sum(amount) AS fees,
 sum(CASE WHEN kind='commission' THEN amount ELSE 0 END) AS commission,
 sum(CASE WHEN kind='shipping' THEN amount ELSE 0 END) AS shipping,
 sum(CASE WHEN kind='ads' THEN amount ELSE 0 END) AS ads
 FROM expense GROUP BY sale
)
SELECT s.*, l.product, l.market, s.qty*s.price AS revenue, c.cost,
 f.commission,f.shipping,f.ads,f.fees,s.qty*s.price-c.cost-f.fees AS profit
FROM sale s JOIN listing l ON s.listing=l.id
JOIN costs c ON c.sale=s.id JOIN fees f ON f.sale=s.id
WHERE s.day BETWEEN ? AND ? ORDER BY s.day,s.id;
