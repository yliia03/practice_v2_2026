from services import ParkingService


def print_menu() -> None:
    print("\n=== Система управління паркувальними місцями ===")
    print("1. Додати тарифне правило")
    print("2. Додати паркувальне місце")
    print("3. Зареєструвати автомобіль")
    print("4. Почати сесію паркування")
    print("5. Завершити сесію та розрахувати вартість")
    print("6. Переглянути місця та сесії")
    print("7. Змінити статус паркувального місця")
    print("8. Редагувати або видалити запис")
    print("9. Пошук, фільтрація та сортування місць")
    print("0. Вихід")


def main() -> None:
    service = ParkingService()

    actions = {
        "1": service.add_tariff,
        "2": service.add_parking_spot,
        "3": service.register_vehicle,
        "4": service.start_parking_session,
        "5": service.finish_parking_session,
        "6": service.list_spots_and_sessions,
        "7": service.manage_spot_status,
        "8": service.edit_or_delete_record,
        "9": service.search_filter_sort_spots,
    }

    while True:
        print_menu()
        choice = input("Оберіть пункт меню: ").strip()

        if choice == "0":
            print("Роботу програми завершено.")
            break

        action = actions.get(choice)
        if action is not None:
            action()
        else:
            print("Невірний пункт меню. Спробуйте ще раз.")


if __name__ == "__main__":
    main()