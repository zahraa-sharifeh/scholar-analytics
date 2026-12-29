from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class WriteRateLimit(Base):
    __tablename__ = "write_rate_limits"

    bucket_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    window_start: Mapped[int] = mapped_column(BigInteger, index=True)
    hit_count: Mapped[int] = mapped_column(default=0)
