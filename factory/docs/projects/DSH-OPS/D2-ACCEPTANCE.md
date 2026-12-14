# book-wholesale D2 验收

- 状态：D2_READY
- 通过：62/62
- Git：main 1275b0de8595c0b316d2f551200e0fdd1a221835
- 数据库：25 表 / 306 字段 / 44 外键
- order_type：varchar(32) default=LIBRARY
- batch_no：varchar(64) nullable=YES
- 分批冒烟：4 + 6 = 10，最终 completed
- 负例隔离：D2_NEGATIVE_PASS，6 项通过
- 未完成：InventoryPool / StockMovement 库存真相未实现；批次级库存余额、批次分配和出库扣减未实现
- 后续快照：库存池、流水、回填与馆配出库已在 `INVENTORY-ACCEPTANCE.md` 单独验收（Git `5cf3a47`）
