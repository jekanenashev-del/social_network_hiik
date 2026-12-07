from passlib.context import CryptContext

# Настраиваем bcrypt
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:

    #Хэширует пароль для сохранения в БД.#
    #Возвращает строку длиной 60 символов.#

    # Защита от ошибки новой версии bcrypt (ограничение в 72 байта)
    safe_password = password[:72]
    return pwd_context.hash(safe_password)

def verify_password(plain_password: str, hashed_password: str) -> bool:

    #Проверяет, совпадает ли введенный пароль с хэшем из БД.
    # Возвращает True, если пароль верный, иначе False.

    safe_password = plain_password[:72]
    return pwd_context.verify(safe_password, hashed_password)
