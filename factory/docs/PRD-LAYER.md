# 需求层：PRD 冻结与确认

回答一个问题：**哪一版需求被谁在什么时候确认过，之后代码是按这一版做的吗。**
在这一层之前，工厂只有合同（`CONTRACT.md`）和工单，没有任何"需求确认"的记录，
画布第 3 段永远是黄的。

## 一条命令一件事

```powershell
cd D:\guli\projects\guli-factory

# 1. 冻结：把项目文档算成不可变的一版（PRD.md / CONTRACT.md / BRIEF*.md，或 --doc 指定）
python scripts\taskctl.py prd-freeze --project GULI-GEO

# 2. 确认：Owner 亲自签，核对磁盘哈希仍等于冻结值才落库
python scripts\taskctl.py prd-confirm --project GULI-GEO --version 1 --note "复核通过"

# 3. 查：各版本、确认人、文档有没有被偷偷改
python scripts\taskctl.py prd-status --project GULI-GEO
python scripts\taskctl.py prd-status --all

# 4. 复核：已确认的那一版，文档还是不是当初那份
python scripts\taskctl.py prd-verify --project GULI-GEO
```

## 硬规矩（都由代码拦，不靠自觉）

| 情况 | 结果 |
| --- | --- |
| 冻结了但没确认就要建单 | 拒绝，提示去 `prd-confirm` |
| 确认之后文档被改过 | `create` 拒绝、`prd-verify` 返回 1，提示出 `--change` 新版 |
| 已确认的版本再改文档、冻结时不写 `--change` | 拒绝：改需求必须写原因 |
| 同一份内容重复冻结 | 幂等，不会产生空版本 |
| 重复确认同一版 | 幂等，输出原确认人和时间 |

## 落库形态

- `prd_versions`：`project_id / version / bundle_hash / docs(JSON) / status / created_at / created_by / note`
  - `status`：`frozen`（待确认）→ `confirmed`（已确认），出新版时旧版变 `superseded`
  - `bundle_hash` = 逐文档 `路径 + sha256` 排序后再哈希，整包一个值
- `prd_confirms`：`project_id / version / bundle_hash / confirmed_by / confirmed_at / note`
- `tasks` 新增两列：`prd_version`、`prd_hash`——建单时自动挂上，事后能查"这单是按哪版需求做的"

## 变更留痕是怎么形成的

改文档 → `bundle_hash` 变 → 旧确认作废（`prd_drift` 能指到具体哪份文件）→
必须 `prd-freeze --change "为什么改"` 出新版 → 重新确认。
所以"需求改过几次、每次为什么改、哪一单对应哪一版"全部可查，不靠聊天记录。

## 谁签

`prd-confirm` 默认签 `OWNER_ID`（`qingchun`），`--by` 可以改但必须写明是谁。
**这一签不该由 AI 代签**：豆包只负责冻结、算哈希、报状态，确认动作留给 Owner 本人。