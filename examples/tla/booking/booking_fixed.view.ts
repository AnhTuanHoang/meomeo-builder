// Gom trạng thái theo điều người vận hành quan tâm: phòng r1 / khung s1 đang thế nào
const count = (v, s) => Object.values(v.st).filter((x) => x === s).length;
export const title = "Đặt phòng r1, khung giờ s1 (2 người dùng) — đã sửa";
export const state = (v) => {
  const a = count(v, "approved"), p = count(v, "pending");
  if (a >= 2) return "Hai lượt cùng được duyệt";
  if (a === 1) return p ? "Đã có lượt duyệt, còn yêu cầu chờ" : "Đã có lượt duyệt";
  return p ? `${p} yêu cầu chờ duyệt` : "Phòng trống";
};
export const step = (action) =>
  ({ Submit: "gửi đặt phòng", Approve: "quản lý duyệt", Reject: "quản lý từ chối", Cancel: "huỷ" })[action] ?? null;
