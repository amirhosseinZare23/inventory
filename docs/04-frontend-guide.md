# Frontend Guide

The frontend is a thin client for the API. Its job is to let you see and exercise each backend phase. Keep it simple: no custom design system, no state library beyond what is listed.

## 1. Stack

| Concern | Choice |
|---|---|
| Build | Vite + React + TypeScript |
| Routing | React Router |
| Server state | TanStack Query |
| HTTP | Axios with interceptors |
| Forms | React Hook Form + Zod |
| Styling | Tailwind CSS, logical utilities only |
| i18n | i18next + react-i18next |
| Font | Vazirmatn (npm package `vazirmatn`, self-hosted) |
| API types | `openapi-typescript`, generated from `backend/schema.yml` |
| Tests | Vitest + React Testing Library (phase 11) |

## 2. Structure

```text
frontend/
├── index.html
├── vite.config.ts
├── scripts/
│   └── check-i18n.mjs            fails when fa and en keys differ
└── src/
    ├── main.tsx
    ├── app/
    │   ├── router.tsx
    │   ├── providers.tsx         QueryClient, i18n, auth
    │   └── layout/               sidebar, header, language switcher, organization switcher
    ├── api/
    │   ├── client.ts             axios instance, token refresh, organization header
    │   ├── schema.d.ts           generated, do not edit
    │   └── errors.ts             maps API error codes to translation keys
    ├── i18n/
    │   └── index.ts
    ├── locales/
    │   ├── fa/                   common.json, auth.json, products.json, ...
    │   └── en/
    ├── components/               DataTable, FormField, Modal, ConfirmDialog, StatusBadge
    ├── lib/
    │   └── format.ts             numbers, money, dates per language
    └── features/
        ├── auth/
        ├── organizations/
        ├── warehouses/
        ├── products/
        └── ...                   one folder per backend app
```

Each feature folder contains its pages, its query hooks (`useProducts`, `useCreateProduct`) and its forms.

## 3. Language switching

Requirements

- Two languages: Persian (`fa`, default) and English (`en`).
- A switcher in the header changes the language immediately, without a reload.
- The choice is saved in `localStorage` and, when the user is logged in, in the profile (`PATCH /users/me/` with `preferred_language`).
- On first visit with no saved choice the language is `fa`.

Direction

- When the language changes, set `document.documentElement.lang` and `document.documentElement.dir` (`rtl` for `fa`, `ltr` for `en`).
- Use Tailwind logical utilities so one layout works in both directions: `ms-*`, `me-*`, `ps-*`, `pe-*`, `start-*`, `end-*`, `text-start`, `text-end`. Do not use `ml-*`, `mr-*`, `pl-*`, `pr-*`, `left-*`, `right-*`, `text-left`, `text-right`.
- Icons that imply direction (arrows, chevrons) are flipped with `rtl:rotate-180`.
- Codes that must stay left-to-right inside Persian text (SKU, order numbers, email) are wrapped in an element with `dir="ltr"`.

Formatting (`src/lib/format.ts`)

- Numbers: `new Intl.NumberFormat(locale)`, where locale is `fa-IR` or `en-US`. Persian digits appear automatically in `fa`.
- Dates: `new Intl.DateTimeFormat(locale, ...)`. With `fa-IR` the browser uses the Persian (Jalali) calendar, so no date library is needed.
- The API always sends and receives Western digits and ISO dates. Convert Persian digits typed by the user to Western digits before sending.

## 4. Translation rules

- No user-visible string is written in a component. Always `t("products:form.name")`.
- Every key exists in both `fa` and `en`. `npm run i18n:check` compares the key sets and fails on any difference. It is part of the standard checks.
- One namespace file per feature, plus `common.json` for shared words and `errors.json` for API error codes.
- Enum values from the API are translated by key: `t("purchases:status.PARTIALLY_RECEIVED")`.
- API errors: `src/api/errors.ts` reads `error.code` and returns `t("errors:" + code)`. Field errors use the field-level `code`. If a code has no translation, show the English `message` from the API as a fallback.
- Notifications are rendered from `type` and `params`: `t("notifications:LOW_STOCK", params)`.

## 5. Persian glossary

Use exactly these terms so the UI is consistent. This table is the only place in the documentation that contains Persian.

| English | Persian |
|---|---|
| Dashboard | داشبورد |
| Organization | سازمان |
| Members | اعضا |
| Role | نقش |
| Owner | مالک |
| Admin | مدیر سیستم |
| Manager | مدیر |
| Operator | اپراتور |
| Viewer | ناظر |
| Warehouse | انبار |
| Product | کالا |
| Category | دسته‌بندی |
| Unit of measurement | واحد اندازه‌گیری |
| SKU | کد کالا |
| Barcode | بارکد |
| Purchase price | قیمت خرید |
| Selling price | قیمت فروش |
| Minimum stock | حداقل موجودی |
| Supplier | تأمین‌کننده |
| Customer | مشتری |
| Inventory | موجودی |
| Quantity | تعداد |
| Stock movement | گردش کالا |
| Stock adjustment | تعدیل موجودی |
| Initial stock | موجودی اولیه |
| Low stock | کمبود موجودی |
| Purchase order | سفارش خرید |
| Receive goods | دریافت کالا |
| Sales order | سفارش فروش |
| Dispatch | ارسال کالا |
| Transfer | انتقال بین انبارها |
| Source warehouse | انبار مبدأ |
| Destination warehouse | انبار مقصد |
| Reports | گزارش‌ها |
| Inventory valuation | ارزش موجودی |
| Audit log | سوابق فعالیت |
| Notifications | اعلان‌ها |
| Draft | پیش‌نویس |
| Submitted | در انتظار تأیید |
| Approved | تأییدشده |
| Rejected | ردشده |
| Partially received | دریافت جزئی |
| Received | دریافت‌شده |
| Confirmed | تأییدشده |
| Dispatched | ارسال‌شده |
| In transit | در حال انتقال |
| Cancelled | لغوشده |
| Active | فعال |
| Inactive | غیرفعال |
| Login | ورود |
| Register | ثبت‌نام |
| Logout | خروج |
| Email | ایمیل |
| Password | رمز عبور |
| Save | ذخیره |
| Cancel (a form) | انصراف |
| Edit | ویرایش |
| Delete | حذف |
| Search | جستجو |
| Language | زبان |
| Insufficient stock | موجودی کافی نیست |

## 6. API client

- `client.ts` creates one Axios instance with `baseURL: "/api/v1"`. The frontend and the API share one origin through Nginx, so there is no CORS setup in the browser.
- Request interceptor: adds `Authorization: Bearer <access>` and, when an organization is selected, `X-Organization-ID`.
- Response interceptor: on `401`, calls `/auth/token/refresh/` once, stores the new tokens and retries the request. If the refresh fails, clears the session and redirects to the login page.
- Token storage: the access token is kept in memory; the refresh token is kept in `localStorage`. This is simple and good enough for this project. An HTTP-only cookie for the refresh token is safer against XSS and is a possible later improvement.
- Types come from `schema.d.ts`. Do not write request or response types by hand.

## 7. Roles in the UI

- `GET /users/me/` returns the memberships. The role for the selected organization decides which buttons and menu items are shown.
- Hiding a button is only for convenience. The server always enforces the permission, and the UI must handle a `403` gracefully.

## 8. Matching frontend commits to backend commits

Every phase ends with one to three **[FE]** commits that add the screens for the endpoints of that phase. Rules:

- A frontend commit only uses endpoints that already exist on the same branch.
- Run `npm run gen:api` at the start of each frontend commit so the types match the current `schema.yml`.
- A frontend commit includes its `fa` and `en` translation keys.
