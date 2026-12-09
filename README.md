# 堤粒 · 地理沙盘岸线垫粒用量与补填

梅浦少年地理教室的四名值班员在沙盘复原岸段时需留每档粒料作对照。过去凭估计发料易领走对照份，发出去的整袋也常被当作全部消耗，补填前后没有统一读数。本 API 按三点深度和断面宽预估正值用量，发料时锁定分档库存，补填后按退料核算净耗并保存三点实测。场景用于地理教具的合成数据。

## 启动

```sh
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
curl -fsS http://127.0.0.1:18506/health
curl -fsS http://127.0.0.1:18506/openapi.json
```

本机网关、后端与 PostgreSQL 使用 18506、19506、18006。Worker 后台拟合，Redis 保存心跳。环境文件设置端口、口令、JWT 和 seed。后端领域代码在 backend/domain，约束在 backend/migrations。宿主可配置 DATABASE_URL、REDIS_URL、JWT_SECRET、PROJECT_ID 后启动 uvicorn main:app 和 python -m core.queue_worker。重复 seed 保留库存余额与账。许可见 LICENSE。

| 账号 | 密码 | 职责 |
|---|---|---|
| admin | admin-hexin-demo | 审查发料和完成后独立见证 |
| operator | operator-hexin-demo | 记录岸槽、发拟合、补填后退料 |
| viewer | viewer-hexin-demo | 看预测、存量和用料台账 |

POST /auth/login 返回 Bearer 凭证。角色见 core/access.py 和迁移 001，粒档在 domain/training.py 和迁移 010/020，运动与完成状态见 domain/movements.py、finishes.py 和迁移 030。

## 教具补填剧本

1. 13:00 GET /banks/BANK-M07 查看断面宽 230 mm，GET /stores/STORE-FINE 细粒 1,000 g，其中留 220 g 对照。
2. 13:10 向 POST /rounds 提交 ref、bank_code、store_code、before_left_mm、before_center_mm、before_right_mm。三点为 6、8、7 mm。
3. 13:15 POST /rounds/{ref}/estimate，查询 GET /jobs/{id}，获得本次细档用量与三个粒档对照估计。
4. 13:20 管理员用 POST /rounds/{ref}/issue 提交 quantity_g。超过 780 g 会伤及对照余量。合规发料时扣库并写出账。
5. 13:40 POST /rounds/{ref}/finish 提交 after_left_mm、after_center_mm、after_right_mm、returned_g。补填后为 1.1、1.4、1.2 mm，退回 45 g，料账按实扣除净施工量。
6. 13:50 管理员 POST /rounds/{ref}/witness。GET /rounds/{ref} 可核对填前、填后、发放与退回，未达平整门槛的轮次不能见证。

## 模型

使用带对数链接的 Gamma 广义线性回归，以缩放的断面宽度、平均槽深和两列粒档指示变量训练 75 条合成正值样本，正则系数 0.01。输出向上取整为克数，保留三个粒档的预测与输入训练摘要。发料、退库和对照余量以台账与实物批次分别约束。
