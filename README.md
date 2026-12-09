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

### 退料校准

补填完成后的净耗（实发减退回）在管理员见证后进入同断面、同粒档的校准样本。后续轮次预测时取最近 20 笔已见证净耗：

- 不足 3 笔时维持 Gamma GLM 原始预测，`calibration=glm_only`；
- 达到 3 笔后，以净耗中位值为中心，把目标粒档和三个粒档备选全部约束在中位值 ±8% 的整数克窗口内（上界向下取整、下界向上取整，保证整克实际偏差不超过 8%）。原始预测落在窗口内记 `history_median`，越界被拉回记 `history_band`。
- `fill_projections` 落库 `history_sample_count`、`history_median_g`、`baseline_g`（校准前 GLM 值）与所用窗口，便于事后审计"预报与净耗中位值相差不超过 8%"。

模型按训练库摘要（`training_digest`）在进程内缓存拟合结果：训练样本不变时，连续预测只做一次 sklearn 拟合，后续为毫秒级矩阵预测。`scripts/benchmark_predictions.py` 构造 20 笔见证历史后连续预测 800 次，验收 p95 低于 700 ms 且全部目标落在 ±8% 带内。

### 幂等发料与退料

`POST /rounds/{ref}/issue` 与 `POST /rounds/{ref}/finish` 接受 `Idempotency-Key` 请求头（8–80 字符，按账号隔离）。占位与库存动作在同一数据库事务内完成：

- 网络中断后用同一把钥匙重试，返回首次结果并带 `X-Idempotent-Replay: true` 响应头，不重复扣库存、不重复登记退回，仍只留一笔净耗；
- 业务校验失败或进程崩溃时占位随事务回滚，钥匙可重新使用；
- 不带钥匙的请求保持原有行为，重复提交由台账主键拒绝（409），同样不会产生第二笔账。

## 测试与基准

```sh
# 需要一个可访问的 PostgreSQL；连接由 DATABASE_URL 指定
python -m pytest tests/ -q
DATABASE_URL=... python -m scripts.benchmark_predictions
```

