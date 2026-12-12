APP_TITLE = "Система управління паркувальними місцями"
VARIANT_NUMBER = 2
DIFFICULTY_LEVEL = "I рівень (10–12 балів)"


def main() -> None:
    print("=" * 50)
    print(f"Варіант № {VARIANT_NUMBER:02d}: {APP_TITLE}")
    print(f"Обраний рівень складності: {DIFFICULTY_LEVEL}")
    print("Програма запущена. Підготовка середовища завершена.")
    print("=" * 50)


if __name__ == "__main__":
    main()