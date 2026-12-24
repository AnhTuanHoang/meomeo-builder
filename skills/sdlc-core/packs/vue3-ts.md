# vue3-ts

extends: — · options: `ui_kit` (lấy từ `profile.ui.kit`), `state` (pinia | none), `router` (vue-router | none), `meta` (vite | nuxt)

## Nhận diện

`package.json` có `vue` ≥ 3 và `typescript` / `vue-tsc`. `nuxt` → `meta: nuxt` (thư mục, routing khác — xem Pitfall). Package manager theo lock file (pnpm / yarn / bun / npm).

## Lệnh

| | Lệnh |
|---|---|
| build | `npm run build` (thường là `vue-tsc -b && vite build`) |
| test | `npx vitest run` |
| test_changed | `npx vitest related {files} --run --passWithNoTests` |
| lint | `npm run lint` (eslint + `eslint-plugin-vue`) && `npx vue-tsc --noEmit` |
| lint_changed | `npx eslint {files}` |
| format | `npx prettier --write .` — chỉ khi dự án đã có prettier |

`vue-tsc` bắt lỗi kiểu trong `.vue` mà `vite build` bỏ qua → luôn có trong build hoặc lint.

## Cấu trúc

```
src/
  main.ts · App.vue
  router/index.ts         # route lazy-load: component: () => import(...)
  stores/                 # Pinia: use<Tên>Store, mỗi domain một file
  api/                    # client HTTP (axios / fetch) + hàm gọi theo tài nguyên, kiểu request/response
  types/                  # kiểu dùng chung (DTO từ API)
  composables/            # use<Tên>.ts — logic tái sử dụng
  components/             # component dùng chung (PascalCase.vue)
  views/ (hoặc pages/)    # màn hình theo route — một SCR-xxx một view
  assets/ · styles/
tests/ hoặc cạnh file: Xxx.spec.ts
```

## Convention mặc định

- `<script setup lang="ts">` + Composition API; không Options API trong code mới.
- Props / emits có kiểu: `defineProps<{...}>()`, `defineEmits<{...}>()`; `withDefaults` cho giá trị mặc định. Không `any`.
- Component tên `PascalCase`, nhiều từ (`UserList.vue`, không `List.vue`); composable `useXxx`; store `useXxxStore`.
- Gọi API chỉ qua `src/api/`, không gọi `axios` trực tiếp trong component. Base URL từ `import.meta.env.VITE_*`.
- State dùng chung giữa nhiều màn hình → Pinia; state cục bộ → `ref` / `reactive` trong component.
- Style `scoped`; màu / khoảng cách lấy từ token / theme của UI kit, không hard-code.
- Text hiển thị qua i18n (`vue-i18n`) nếu dự án đa ngôn ngữ.

## Checklist implement

- Màn hình có đủ trạng thái: đang tải / rỗng / lỗi / không quyền (theo SCR).
- Form: validate phía client khớp message-list và validate của API; disable nút khi đang gửi (chống double submit).
- Route mới: lazy-load, `meta` quyền (`requiresAuth`, role) + guard xử lý.
- Biến môi trường mới `VITE_*` → `sample-variable` + khai báo kiểu trong `env.d.ts`.
- Dọn listener / timer / subscription trong `onUnmounted`.
- `vue-tsc --noEmit` pass.

## Checklist review

- `v-html` với dữ liệu người dùng — critical (XSS).
- Token / secret lưu trong code hoặc `VITE_*` (bị đóng gói ra client) — critical.
- Phân quyền chỉ ẩn nút ở client mà API không kiểm tra — major (ghi cho phía backend).
- Mất reactivity: destructure `props` / `reactive` (Vue < 3.5), gán đè cả `reactive` — major.
- `v-for` thiếu `:key` ổn định, `v-if` cùng `v-for` trên một phần tử — major.
- Mutate prop trực tiếp — major.
- `any`, `// @ts-ignore` không lý do — minor/major.
- Gọi API trong `watch` không huỷ request cũ → race condition hiển thị dữ liệu cũ — major.

## Test

- Vitest + `@vue/test-utils` (`mount` / `shallowMount`), `jsdom` / `happy-dom`.
- Pinia trong test: `createTestingPinia` (`@pinia/testing`).
- Mock API ở lớp `src/api/` (hoặc MSW), không mock nội bộ component.
- Tên `Xxx.spec.ts` / `Xxx.test.ts` (hook tìm test theo tên này). E2E (Playwright) chạy ở `/sdlc-builder:test`.

## Pitfall

- `ref` trong template tự unwrap, trong script phải `.value`.
- `watch` một thuộc tính của `reactive` → dùng getter `() => state.x`.
- Nuxt: routing theo `pages/`, auto-import, `useFetch` / `useAsyncData` cho SSR — không dùng `axios` trực tiếp trong `setup` SSR.
- `import.meta.env` chỉ chứa biến tiền tố `VITE_`; giá trị được nhúng lúc build, không đổi được lúc chạy nếu không cấu hình runtime config.
