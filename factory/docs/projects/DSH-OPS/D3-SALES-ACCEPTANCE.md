# book-wholesale D3 与销售分配验收

- 状态：D3_SALES_READY
- 通过：56/56
- Git：main bffd00ae2246a46323725ff7ba27434dab756667
- 数据库：32 表 / 371 字段 / 56 外键
- D3 样例：D3_MARC_SAMPLE_PASS，20 条（18 READY / 2 MARC_INCOMPLETE），导出 18
- 销售链路：SALES_ALLOCATION_TEST_PASS，分配 6 / 出库 6 / 池余 4
- 释放/取消：confirmed / cancelled；取消释放 4 件，未写负向流水
- 已出库取消拒绝：true
- 超卖：true；半分配：0
- 未完成：真实 MARC21/CNMARC 来源和完整字段解析未做；库存预占过期未做；零售出库未做；权限隔离和跨组织校验未做
