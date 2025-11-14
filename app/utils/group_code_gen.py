import secrets
import math
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.db.models import Group

# Constants
G = 6.67430e-11
c = 299792458
M_sun = 1.989e30


async def _is_code_unique(session: AsyncSession, code: str) -> bool:

    result = await session.execute(
        select(Group).where(Group.group_code == code)
    )
    return result.scalar_one_or_none() is None


async def generate_group_code(session: AsyncSession) -> str:

    while True:
        # Use secure randomness
        num1 = round(secrets.randbelow(5000) / 10, 1)
        num2 = round(secrets.randbelow(5000) / 10, 1)

        mass_solar = num1 + num2
        mass_kg = mass_solar * M_sun

        schwarzschild_radius = (2 * G * mass_kg) / (c ** 2)
        radius_rounded = round(schwarzschild_radius, 5)

        radius_str = str(radius_rounded).replace('.', '')

        if not radius_str:
            radius_str = "00000"

        first_five_digits = ''.join(secrets.choice(radius_str) for _ in range(5))

        if await _is_code_unique(session, first_five_digits):
            return first_five_digits