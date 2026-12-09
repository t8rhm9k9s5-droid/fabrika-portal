// 09.12.2026: точки подключения для правок по зонам камер. Каждый app/zone_<зона>.js кладёт свою функцию в ZONE_BUILDERS; buildZones() вызывается после buildLand().
var ZONE_BUILDERS = [];
function buildZones() { for (var i = 0; i < ZONE_BUILDERS.length; i++) { try { ZONE_BUILDERS[i](); } catch (e) { console.error('zone', i, e); } } }
