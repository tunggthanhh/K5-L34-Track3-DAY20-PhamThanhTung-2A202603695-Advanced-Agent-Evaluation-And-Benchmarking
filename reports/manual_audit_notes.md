# Manual Audit Notes (5 Trajectories)

1. **`traj_005`** (`retail_016`) — **FAIL** (`raw_status=fail`, `termination_reason=agent_transfer`)
   - **Nhãn audit cuối:** `Simulator-Drift`.
   - **Bằng chứng:** User yêu cầu `"You want to exchange the Yoga Mat from order #W4296482 for the thickness 6mm, color pu..."`, nhưng hội thoại kết thúc bằng `"Transfer successful"` sau 2 user turns.

2. **`traj_008`** (`retail_000`) — **FAIL** (`raw_status=fail`, `termination_reason=user_stop`)
   - **Nhãn audit cuối:** `Ambiguous-Instruction` (Exclude).
   - **Bằng chứng:** User yêu cầu `"You want to return the Yoga Mat you bought recently, refund to the original payment..."`, kết thúc bình thường `"No, that's all. ###STOP###"` sau 4 user turns nhưng `raw_status=fail`.

3. **`traj_016`** (`retail_024`) — **FAIL** (`raw_status=fail`, `termination_reason=infra_error`)
   - **Nhãn audit cuối:** `Env-Flake`.
   - **Bằng chứng:** Mới qua 1 user turn (`"You want to return the Water Bottle..."`), hệ thống dừng với `termination_reason="infra_error"`.

4. **`traj_009`** (`retail_013`) — **PASS** (`raw_status=pass`, `u_turns=2`)
   - **Nhãn audit cuối:** `Simulator-Drift` (premature stop).
   - **Bằng chứng:** User yêu cầu đổi địa chỉ giao hàng `"change the shipping address of order #W4279047 to 896 Lakeview Dr..."`, nhưng ở turn 2 user đột ngột dừng `"Actually, never mind. ###STOP###"` và vẫn được chấm `pass`.

5. **`traj_024`** (`retail_008`) — **PASS** (`raw_status=pass`, `u_turns=2`)
   - **Nhãn audit cuối:** `Simulator-Drift` (premature stop).
   - **Bằng chứng:** User yêu cầu hủy đơn `"cancel order #W2232006. Your reason: found it cheaper elsewhere."`, ở turn 2 user nói `"Actually, never mind. ###STOP###"` và được chấm `pass`.
