"""상권 중심 좌표(EPSG:5181, 미터)를 위도·경도로 바꾼다. 별도 패키지 없이 계산한다."""
import numpy as np


_A, _F = 6378137.0, 1 / 298.257222101          # GRS80
_LAT0, _LON0 = np.radians(38.0), np.radians(127.0)
_X0, _Y0 = 200000.0, 500000.0


def to_latlon(x, y):
    """횡단 메르카토르 역변환. 서울 범위에서 오차는 1m보다 훨씬 작다."""
    e2 = _F * (2 - _F)
    ep2 = e2 / (1 - e2)

    def arc(lat):
        return _A * ((1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256) * lat
                     - (3 * e2 / 8 + 3 * e2**2 / 32 + 45 * e2**3 / 1024) * np.sin(2 * lat)
                     + (15 * e2**2 / 256 + 45 * e2**3 / 1024) * np.sin(4 * lat)
                     - (35 * e2**3 / 3072) * np.sin(6 * lat))

    mu = (arc(_LAT0) + np.asarray(y, float) - _Y0) / (_A * (1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256))
    e1 = (1 - np.sqrt(1 - e2)) / (1 + np.sqrt(1 - e2))
    p = (mu + (3 * e1 / 2 - 27 * e1**3 / 32) * np.sin(2 * mu)
         + (21 * e1**2 / 16 - 55 * e1**4 / 32) * np.sin(4 * mu)
         + (151 * e1**3 / 96) * np.sin(6 * mu))
    c, t = ep2 * np.cos(p) ** 2, np.tan(p) ** 2
    n = _A / np.sqrt(1 - e2 * np.sin(p) ** 2)
    r = _A * (1 - e2) / (1 - e2 * np.sin(p) ** 2) ** 1.5
    d = (np.asarray(x, float) - _X0) / n
    lat = p - (n * np.tan(p) / r) * (d**2 / 2 - (5 + 3 * t + 10 * c - 4 * c**2 - 9 * ep2) * d**4 / 24
                                     + (61 + 90 * t + 298 * c + 45 * t**2 - 252 * ep2 - 3 * c**2) * d**6 / 720)
    lon = _LON0 + (d - (1 + 2 * t + c) * d**3 / 6
                   + (5 - 2 * c + 28 * t - 3 * c**2 + 8 * ep2 + 24 * t**2) * d**5 / 120) / np.cos(p)
    return np.degrees(lat), np.degrees(lon)
