# Люблю

Романтическое приложение без имён — только о том, как люблю. Красивые анимации, мягкий визуальный язык, сборка в Android APK.

## Запуск в браузере

```bash
cd love-app
npm install
npm run dev
```

## APK

Готовый debug APK: [`releases/Lublyu-debug.apk`](releases/Lublyu-debug.apk)

Собрать заново:

```bash
cd love-app
npm run android:apk
```

Нужны `ANDROID_HOME` и JDK. APK появится в `love-app/android/app/build/outputs/apk/debug/app-debug.apk`.

## Содержание

- Герой с брендом **Люблю**
- Поэтические строки о том, как звучит любовь
- Интерактивные чувства (нажми, чтобы открыть)
- Финал без имён
- Анимации: лепестки, появление текста, сердца по касанию
