# LIBRETAIL lessons（测试夹具）

- 测试夹具：先跑 `prisma validate` 再生成 migration，避免 schema 语法错误拖到最后。
- 测试夹具：`Book.stockQty` 回填前先备份并记录总库存，否则对账差异无从判断。
- 测试夹具：到货双写必须同时检查 `StockMovement` 和旧 `stockQty`，只看一边会漏。
