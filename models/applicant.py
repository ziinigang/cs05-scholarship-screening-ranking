
"""Domain model: an applicant (constructor, protected and private attributes)."""


class Applicant:
    def __init__(
        self,
        student_no,
        name,
        gwa,
        income,
        province,
        municipality,
        essay_score=None,
    ):
        self.student_no = student_no
        self.name = name
        self.province = province
        self.municipality = municipality

        self.essay_score = (
            None if essay_score is None or essay_score == ""
            else float(essay_score)
        )

        self._gwa = float(gwa)
        self.__income = float(income)

    @property
    def gwa(self):
        return self._gwa

    @property
    def income(self):
        return self.__income

    def __repr__(self):
        return f"Applicant({self.student_no!r}, {self.name!r}, gwa={self._gwa})"
