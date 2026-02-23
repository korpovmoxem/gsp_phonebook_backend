class AppCustomError(Exception):
    status_code = 500
    detail = 'Внутренняя ошибка сервера'
    headers = None

    def __init__(self, detail=None, status_code=None, headers=None):
        if detail:
            self.detail = detail
        if status_code:
            self.status_code = status_code
        if headers:
            self.headers = headers

        super().__init__(self.detail)


class EmployeeNotFoundError(AppCustomError):
    status_code = 404
    detail = 'Сотрудник не найден'


class OrganizationNotFoundError(AppCustomError):
    status_code = 404
    detail = 'Организация не найдена'


class DepartmentNotFoundError(AppCustomError):
    status_code = 404
    detail = 'Подразделение не найдено'


class EmployeeNotEditableError(AppCustomError):
    status_code = 422
    detail = 'Сотрудник недоступен для редактирования'


class InvalidVerificationCodeError(AppCustomError):
    status_code = 401
    detail = 'Неверный код верификации'


class EmployeeWithoutEmailError(AppCustomError):
    status_code = 422
    detail = 'У сотрудника отсутствует Email'


class DailyEditLimitExceededError(AppCustomError):
    status_code = 429
    detail = 'Превышен лимит попыток редактирования данных.'
    #detail = 'Редактирование данных доступно один раз в день'


class DailyVerificationLimitExceededError(AppCustomError):
    status_code = 429
    detail = 'Превышен лимит попыток отправки кода.'
    #detail = 'Отправка кода проверки доступна один раз в день'


class SendEmailError(AppCustomError):
    pass


class NoParamsToEditEmployee(AppCustomError):
    status_code = 400
    detail = 'Не переданы параметры для изменения данных сотрудника'


class FileGenerationNotFoundError(AppCustomError):
    status_code = 404
    detail = 'Не найден файл'


class FileGenerationError(AppCustomError):
    status_code = 503
    detail = 'Ошибка при генерации файла'


class AuthSessionIdMissing(AppCustomError):
    status_code = 401
    detail = 'Отсутствует session_id в cookie'


class AuthSessionInvalid(AppCustomError):
    status_code = 401
    detail = 'Неверный session_id или устаревшая сессия'


class AuthSessionInvalidIpAddress(AppCustomError):
    status_code = 401
    detail = 'IP-адрес клиента не совпадает с адресом сессии'


class AuthSessionSSOError(AppCustomError):
    status_code = 406
    detail = 'Не удалось авторизоваться через SSO'


class AuthSessionInvalidCredentials(AppCustomError):
    status_code = 401
    detail = 'Неверный логин или пароль'


class AuthSessionRequiredRole(AppCustomError):
    status_code = 403
    detail = 'Недостаточно прав пользования ресурсом'


class AuthNotAllowedRedirectHost(AppCustomError):
    status_code = 403
    detail = 'Переадресация на указанный адрес запрещена'