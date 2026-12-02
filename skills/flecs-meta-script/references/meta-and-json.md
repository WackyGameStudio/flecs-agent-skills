# Flecs Meta, Units & JSON 직렬화 레퍼런스 (`Flecs v4.2.0`)

## 1. C++ `flecs::meta` 등록 패턴
```cpp
world.import<flecs::units>();

// 1) 중첩 타입은 상위 타입보다 먼저 등록!
world.component<Point>()
    .member<float>("x")
    .member<float>("y");

// 2) Enum / Bitmask
enum class Color { Red, Green, Blue };
world.component<Color>()
    .constant("Red", Color::Red)
    .constant("Green", Color::Green)
    .constant("Blue", Color::Blue);

struct Toppings : flecs::bitmask {
    static constexpr uint32_t Bacon = 0x1;
    static constexpr uint32_t Cheese = 0x2;
};
world.component<Toppings>()
    .bit("Bacon", Toppings::Bacon)
    .bit("Cheese", Toppings::Cheese);

// 3) 상위 타입 + Units + Ranges + Entity 참조
struct Sensor {
    Point origin;
    double temp_c;
    flecs::entity_t target; // raw entity_t만 지원
    uint32_t flags;
};
world.component<Sensor>()
    .member<Point>("origin")
    .member<double, flecs::units::temperature::Celsius>("temp_c")
    .range(0.0, 120.0).warning_range(0.0, 80.0).error_range(0.0, 100.0)
    .member(flecs::Entity, "target")
    .member<Toppings>("flags");
```
- **플랫폼 이식성(`portable_type`)**: `int32_t`/`uintptr_t` 대신 `.member(flecs::I32, "i32")`, `.member(flecs::Uptr, "ptr")` 사용.

## 2. 자동 리플렉션 (`ECS_STRUCT`, `ECS_ENUM`, `ECS_BITMASK`)
- C 매크로 `ECS_STRUCT(Line, { Point start; Point stop; });`, `ECS_ENUM(Color, { Red, Green, Blue });`, `ECS_BITMASK(...)` (`ECS_PRIVATE`로 리플렉션 제외 마킹 가능).
- **C 등록**: `ECS_META_COMPONENT(world, Point);` 후 `ECS_META_COMPONENT(world, Line);` (참조되는 하위 타입부터 등록).
- **C++ 등록**: 최상위 컴포넌트 등록 시 자동 감지되나, **멤버로만 쓰이는 중첩 struct/enum**은 `world.component<Point>();`를 먼저 수동 호출해야 한다.

## 3. Opaque STL 매핑 (`std::string`, `std::vector<T>`, `std::optional<T>`)
```cpp
world.component<std::string>()
    .opaque(flecs::String)
    .serialize([](const flecs::serializer *s, const std::string *d) {
        const char *c = d->c_str();
        return s->value(flecs::String, &c);
    })
    .assign_string([](std::string *d, const char *v) { *d = v; });
```
- `std::vector<T>`: `.opaque(std_vector_support<T>)` (`as_type(world.vector<T>())` + `serialize` + `count` + `resize` + `ensure_element`).
- `std::optional<T>`: `world.vector<T>()`로 매핑 (`count == 0` ↔ `std::nullopt`, `count == 1` ↔ `[val]`).

## 4. Runtime Cursor & Custom Serializer
- **Cursor**: `flecs::cursor cur = world.cursor<T>(&val);` → `cur.push()`, `cur.member("origin")`, `cur.set_float(...)`, `cur.pop()`, `cur.get_unit()`.
- **Dynamic Runtime Component**: `auto pt = world.component("Pt").member<float>("x").member<float>("y");` → `void *p = e.ensure(pt);`
- **Custom Serializer**: `type.get<flecs::TypeSerializer>().ops` 순회 (`EcsOpPushStruct`, `EcsOpPushArray`, `EcsOpPushVector`, `EcsOpForward`, `EcsOpEnum`, `EcsOpBitmask`, `EcsOpEntity` 등).

## 5. JSON 직렬화 / 역직렬화
- 값: `world.to_json(&val)` / `world.from_json(&val, json)`
- 엔티티: `e.to_json()` / `e.from_json(json)` (`"ids"`, `"values"` 지원)
- 쿼리: `q.iter().to_json(&desc)` (`serialize_values = true`, `serialize_fields = false` 등)
- 월드: `auto snap = world_a.to_json();` → 동일 모듈 import 후 `world_b.from_json(snap);`
