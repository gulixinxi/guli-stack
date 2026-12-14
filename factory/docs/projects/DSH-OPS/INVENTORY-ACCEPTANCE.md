# book-wholesale 库存池验收

- 状态：INVENTORY_READY
- 通过：44/44
- Git：main 5cf3a47625439d56fc48bc41cff18cc5633e0436
- 组织：2 个；库存池：2 个；流水：2 条
- 回填：INVENTORY_BACKFILL_PASS，book=9 / pool=9，差异 0
- 收货入池 + 出库：INVENTORY_TEST_PASS，入 5 / 出 2 / 余 3
- 幂等：true；余额不足拒绝：true
- 未完成：销售订单、订单分配和自动批次选择未做；零售出库未做；库存预占和释放未做；D3 书目适配器骨架未做
