from dataclasses import dataclass, field
from datetime import datetime, date
from typing import Any, Optional, Self, TypeVar

TYPE_CLASS_MAPPING: dict[str, type[AsobiticketData]] = {}

DEFAULT_DATE_STR = "2026-06-06"
DEFAULT_DATETIME_STR = "2026-06-06T23:59:59.999+09:00"
DEFAULT_DATE = date.strptime(DEFAULT_DATE_STR, "%Y-%m-%d")
DEFAULT_DATETIME = datetime.fromisoformat(DEFAULT_DATETIME_STR)

T = TypeVar("T")


def _from_dict(cls: type[T], data: dict) -> T:
    if not isinstance(data, dict):
        raise TypeError("data should be a dict.")

    instance = cls()

    for k, v in data.items():
        if hasattr(instance, k):
            setattr(instance, k, v)

    return instance


def _pick(data: dict | AsobiticketData, pool: dict[str, AsobiticketData]):
    if isinstance(data, AsobiticketData):
        return data

    if not isinstance(data, dict):
        raise TypeError("data should be a dict.")

    if "id" not in data:
        raise ValueError("id not found in data.")

    if data["id"] not in pool:
        return data

    return pool[data["id"]]


class AsobiticketData:
    """아소비티켓 데이터들의 base class"""
    id: str
    type: str

    class Attributes:
        def parse(self):
            """문자열 형태로 직렬화되어 있는 속성값들을 적절한 형태로 가공한다."""
            pass

        @classmethod
        def from_dict(cls, data: dict) -> Self:
            instance = _from_dict(cls, data)
            instance.parse()
            return instance

    class Relationships:
        def update(self, pool: dict):
            """id만 저장되어 있는 dict를 실제 데이터 객체로 연결한다."""

            if not isinstance(pool, dict):
                raise TypeError("data should be a dict.")

            for k in vars(self):
                v = getattr(self, k)

                # 이미 처리된 경우.
                if v is None or isinstance(v, AsobiticketData):
                    continue

                # list면 중간에 dict가 있는지 확인하고 업데이트한다.
                if isinstance(v, list):
                    new_v = [_pick(item, pool) for item in v]
                    setattr(pool, k, new_v)
                    continue

                # 이 지점에서 v는 {} 또는 {"data":...} 이어야 한다.
                if not isinstance(v, dict):
                    raise TypeError("data should be a dict.")

                if len(v) == 0:
                    setattr(self, k, None)
                    continue

                if "data" in v:
                    data = v["data"]

                    # data는 None이거나, dict 이거나, list[dict] 이어야 함.
                    if data is None:
                        setattr(self, k, None)
                        continue

                    if isinstance(data, dict):
                        setattr(self, k, _pick(data, pool))
                        continue

                    if isinstance(data, list):
                        new_v = [_pick(item, pool) for item in data]
                        setattr(self, k, new_v)
                        continue

                    raise TypeError("data should be dict or list.")

                else:
                    raise ValueError("data not found in a dict.")

        def propagate(self, data: AsobiticketData):
            """연관 항목들에 백링크를 전파한다."""

            assert data.relationships is self

            for k in vars(self):
                v = getattr(self, k)

                if isinstance(v, AsobiticketData):
                    v.backlinks.append(data)

                if isinstance(v, list):
                    for item in v:
                        if isinstance(item, AsobiticketData):
                            item.backlinks.append(data)

        @classmethod
        def from_dict(cls, data: dict) -> Self:
            return _from_dict(cls, data)

    class Metadata:
        def update(self, data: dict):
            # 아직 meta를 저장한 데이터는 못 본 듯... 일단 건너뜀
            pass

        @classmethod
        def from_dict(cls, data: dict) -> Self:
            return _from_dict(cls, data)

    class Backlinks:
        def append(self, other):
            """백링크를 추가한다."""
            if not isinstance(other, AsobiticketData):
                return

            if not hasattr(self, other.type) or getattr(self, other.type) is None:
                setattr(self, other.type, [])

            # 중복검사
            if other not in getattr(self, other.type):
                getattr(self, other.type).append(other)

    attributes: Attributes
    relationships: Relationships
    meta: Metadata
    backlinks: Backlinks

    def __eq__(self, other):
        if not isinstance(other, AsobiticketData):
            return False

        return self.id == other.id and self.type == other.type

    def __hash__(self):
        return hash((self.id, self.type))

    @staticmethod
    def from_dict(data: dict) -> AsobiticketData:
        if data["type"] not in TYPE_CLASS_MAPPING:
            raise ValueError(f"Unknown type: {data['type']}")

        cls = TYPE_CLASS_MAPPING[data["type"]]
        instance = cls()
        instance.id = data["id"]

        instance.attributes = instance.Attributes.from_dict(data.get("attributes", {}))
        instance.relationships = instance.Relationships.from_dict(data.get("relationships", {}))
        instance.meta = instance.Metadata.from_dict(data.get("meta", {}))
        instance.backlinks = instance.Backlinks()

        return instance


# Leafs
class Notice(AsobiticketData):
    """페이지 상단에 공지사항(결제필요, 티켓발행 등등)이 존재하는지 여부"""
    type = "notice"

    @dataclass
    class Attributes(AsobiticketData.Attributes):
        active: bool = False

    attributes: Attributes


class Image(AsobiticketData):
    """이미지 주소 저장"""
    type = "image"

    @dataclass
    class Attributes(AsobiticketData.Attributes):
        reading_urls: dict[str, str] = field(default_factory=dict)

    attributes: Attributes


class TicketReceptionMethod(AsobiticketData):
    """티켓 수령방법. 현재는 디지털티켓 / MOALA 두 개가 있는듯"""
    type = "ticket_reception_method"

    @dataclass
    class Attributes(AsobiticketData.Attributes):
        name: str = ""
        description: str = ""

    attributes: Attributes

    def __repr__(self):
        return self.attributes.description


class Act(AsobiticketData):
    """개별 공연 정보"""
    type = "act"

    @dataclass
    class Attributes(AsobiticketData.Attributes):
        name: str = ""
        prefecture_code: int = -1
        venue: str = ""
        performance_date: date = DEFAULT_DATE
        opens_at: Optional[datetime] = None
        performance_starts_at: Optional[datetime] = None
        performance_ends_at: Optional[datetime] = None
        attention_body: str = ""
        ticket_attention_body: str = ""
        refund_attention_body: str = ""
        ticket_tearable_period_starts_at: Optional[datetime] = None
        ticket_tearable_period_ends_at: Optional[datetime] = None
        resale_period_starts_at: Optional[datetime] = None
        resale_period_ends_at: Optional[datetime] = None
        resale_listing_main_body: Optional[str] = None
        resale_final_lottery_completed: bool = False
        resale_lottery_in_progress: bool = False

        def parse(self):
            if isinstance(self.performance_date, str):
                self.performance_date = datetime.strptime(self.performance_date, "%Y-%m-%d")
            if isinstance(self.opens_at, str):
                self.opens_at = datetime.fromisoformat(self.opens_at)
            if isinstance(self.performance_starts_at, str):
                self.performance_starts_at = datetime.fromisoformat(self.performance_starts_at)
            if isinstance(self.performance_ends_at, str):
                self.performance_ends_at = datetime.fromisoformat(self.performance_ends_at)
            if isinstance(self.ticket_tearable_period_starts_at, str):
                self.ticket_tearable_period_starts_at = datetime.fromisoformat(self.ticket_tearable_period_starts_at)
            if isinstance(self.ticket_tearable_period_ends_at, str):
                self.ticket_tearable_period_ends_at = datetime.fromisoformat(self.ticket_tearable_period_ends_at)
            if isinstance(self.resale_period_starts_at, str):
                self.resale_period_starts_at = datetime.fromisoformat(self.resale_period_starts_at)
            if isinstance(self.resale_period_ends_at, str):
                self.resale_period_ends_at = datetime.fromisoformat(self.resale_period_ends_at)

    attributes: Attributes

    rel_entries: list[Entry]
    rel_receptions: list[Reception]
    rel_tour: Tour

    def __repr__(self):
        tour_name = self.rel_tour.attributes.name
        return f"{tour_name} {self.attributes.name}"


class SeatPlan(AsobiticketData):
    """1좌석당 금액 정보"""
    type = "seat_plan"

    @dataclass
    class Attributes(AsobiticketData.Attributes):
        name: str = ""
        price: int = 0

    attributes: Attributes

    def __repr__(self):
        return f"{self.attributes.price}"


class Seat(AsobiticketData):
    """좌석 종류"""
    type = "seat"

    @dataclass
    class Attributes(AsobiticketData.Attributes):
        name: str = ""
        resale_enabled: bool = False
        resale_all_listing_required: bool = False

    @dataclass
    class Backlinks(AsobiticketData.Backlinks):
        choice: list[Choice] = field(default_factory=list)

    attributes: Attributes
    backlinks: Backlinks

    def __repr__(self):
        return self.attributes.name


class PaymentMethod(AsobiticketData):
    """결제 방법"""
    type = "payment_method"

    @dataclass
    class Attributes(AsobiticketData.Attributes):
        name: str = ""
        description: str = ""
        arbitrary: bool = False
        available_for_payment_method_change: bool = False
        available_until_at: Optional[datetime] = None

        def parse(self):
            if isinstance(self.available_until_at, str):
                self.available_until_at = datetime.fromisoformat(self.available_until_at)

    attributes: Attributes

    def __repr__(self):
        return self.attributes.description


# Branches
class User(AsobiticketData):
    """사용자 정보"""
    type = "user"

    @dataclass
    class Attributes(AsobiticketData.Attributes):
        uid: str = ""
        name: str = ""
        email: str = ""
        phone_number: str = ""
        member_rank: int = 0
        birthdate: date = DEFAULT_DATE
        has_verified_phone_number: bool = False
        has_verified_face_image: bool = False

        def parse(self):
            if isinstance(self.birthdate, str):
                self.birthdate = date.strptime(self.birthdate, "%Y-%m-%d")

    @dataclass
    class Relationships(AsobiticketData.Relationships):
        notices: list[Notice] = field(default_factory=list)

    @dataclass
    class Backlinks(AsobiticketData.Backlinks):
        entry: list[Entry] = field(default_factory=list)

    attributes: Attributes
    relationships: Relationships
    backlinks: Backlinks

    def __repr__(self):
        return f"{self.attributes.name} ({self.attributes.email})"


class Booth(AsobiticketData):
    """아소비티켓 첫 페이지에 표시되는 응모부스 정보"""
    type = "booth"

    @dataclass
    class Attributes(AsobiticketData.Attributes):
        slug: str = ""
        name: str = ""
        status: str = ""
        main_body: str = ""
        entry_opening_receptions_count: int = 0
        recent_reception_entry_period_starts_at: Optional[datetime] = None

        def parse(self):
            if isinstance(self.recent_reception_entry_period_starts_at, str):
                self.recent_reception_entry_period_starts_at = datetime.fromisoformat(
                    self.recent_reception_entry_period_starts_at)

    @dataclass
    class Relationships(AsobiticketData.Relationships):
        cover_image: Optional[Image] = None

    @dataclass
    class Backlinks(AsobiticketData.Backlinks):
        tour: list[Tour] = field(default_factory=list)

    attributes: Attributes
    relationships: Relationships
    backlinks: Backlinks

    def __repr__(self):
        return self.attributes.name


class Tour(AsobiticketData):
    """공연 정보.

    Tour은 일련의 연관된 공연들(Act)을 하나로 묶는 개념이다.
    근데 왜 Tour와 Act가 직접적으로 연결되지 않는지 의문."""
    type = "tour"

    @dataclass
    class Attributes(AsobiticketData.Attributes):
        name: str = ""
        status: str = ""
        ticket_caution_body: str = ""
        ticket_attention_body: str = ""

    @dataclass
    class Relationships(AsobiticketData.Relationships):
        booth: Optional[Booth] = None

    @dataclass
    class Backlinks(AsobiticketData.Backlinks):
        reception: list[Reception] = field(default_factory=list)

    attributes: Attributes
    relationships: Relationships
    backlinks: Backlinks

    rel_acts: list[Act]

    def __repr__(self):
        return self.attributes.name


class SeatPlanChoice(AsobiticketData):
    """좌석 선택 정보. 좌석 금액 정보와 선택 좌석 수를 저장한다."""
    type = "seat_plan_choice"

    @dataclass
    class Attributes(AsobiticketData.Attributes):
        unit_amount: int = 0
        quantity: int = 0
        amount: int = 0
        resalable_quantity: int = 0

    @dataclass
    class Relationships(AsobiticketData.Relationships):
        seat_plan: Optional[SeatPlan] = None

    @dataclass
    class Backlinks(AsobiticketData.Backlinks):
        choice: list[Choice] = field(default_factory=list)

    attributes: Attributes
    relationships: Relationships
    backlinks: Backlinks

    def __repr__(self):
        return f"{self.attributes.quantity} {self.attributes.amount}"


class Reception(AsobiticketData):
    """티켓응모 접수 세션을 나타냄.

    예를 들면 아소비 프리미엄 선행, 시리얼코드 선행, 게임 선행, 일반 선행, 선착순, 리세일 등등을 말한다.
    하나의 공연(Tour) 안에 여러 개의 접수 세션(Reception)이 존재하며, 각 접수 세션에 응모 정보(Entry)가 생성된다.
    """
    type = "reception"

    @dataclass
    class Attributes(AsobiticketData.Attributes):
        name: str = ""
        status: str = ""
        entry_type: str = ""
        winning_type: str = ""
        top_body: str = ""
        main_body: str = ""
        payment_method_description_body: str = ""
        ticket_reception_method_description_body: str = ""
        attention_body: str = ""
        choices_unranked: bool = False
        min_choices_count: int = 0
        max_choices_count: int = 0
        pre_companions_required: bool = False
        member_rank_authorization_required: bool = False
        companions_member_rank_authorization_required: bool = False
        authorized_member_ranks: list = field(default_factory=list)
        member_rank_authorization_name: Any = None
        member_rank_authorization_description: Any = None
        member_rank_authorization_body: Any = None
        member_rank_authorization_button_text: Any = None
        member_rank_authorization_button_url: Any = None
        access_control_kind: Any = None
        access_control_scope: Any = None
        access_control_serial_code_code_label: Any = None
        access_control_serial_code_password_label: Any = None
        access_control_keyword_label: Any = None
        identity_verification_kind: Any = None
        identity_verification_behavior: Any = None
        identity_verification_entry_scope: Any = None
        entry_period_status: str = ""
        entry_period_starts_at: Optional[datetime] = None
        entry_period_ends_at: Optional[datetime] = None
        result_announcement_scheduled_at: Optional[datetime] = None
        deposit_period_starts_at: Optional[datetime] = None
        deposit_period_ends_at: Optional[datetime] = None
        act_unification_required: bool = False
        seat_unification_required: bool = False
        quantity_unification_required: bool = False
        companion_unification_required: bool = False

        def parse(self):
            if isinstance(self.entry_period_starts_at, str):
                self.entry_period_starts_at = datetime.fromisoformat(self.entry_period_starts_at)
            if isinstance(self.entry_period_ends_at, str):
                self.entry_period_ends_at = datetime.fromisoformat(self.entry_period_ends_at)
            if isinstance(self.result_announcement_scheduled_at, str):
                self.result_announcement_scheduled_at = datetime.fromisoformat(self.result_announcement_scheduled_at)
            if isinstance(self.deposit_period_starts_at, str):
                self.deposit_period_starts_at = datetime.fromisoformat(self.deposit_period_starts_at)
            if isinstance(self.deposit_period_ends_at, str):
                self.deposit_period_ends_at = datetime.fromisoformat(self.deposit_period_ends_at)

    @dataclass
    class Relationships(AsobiticketData.Relationships):
        tour: Optional[Tour] = None
        resale_act: Optional[Act] = None
        cover_image: Optional[Image] = None
        acts: Optional[list[Act]] = None
        payment_methods: Optional[list[PaymentMethod]] = None
        ticket_reception_methods: Optional[list[TicketReceptionMethod]] = None

    @dataclass
    class Backlinks(AsobiticketData.Backlinks):
        entry: list[Entry] = field(default_factory=list)

    attributes: Attributes
    relationships: Relationships
    backlinks: Backlinks

    rel_acts: list[Act]

    def __repr__(self):
        tour_name = self.relationships.tour.attributes.name
        return f"{tour_name} {self.attributes.name}"


class Choice(AsobiticketData):
    """응모 선택. 공연+좌석종류를 조합한다.

    한 응모에서 여려 좌석 종류에 응모할 수 있는데, 이 경우 position에 따라 응모 순서가 결정된다."""
    type = "choice"

    @dataclass
    class Attributes(AsobiticketData.Attributes):
        amount: int = 0
        position: int = 0
        won: bool = False
        tickets_issued: bool = False
        refundable: bool = False
        refundable_unit: Any = None
        refundable_period_starts_at: Optional[datetime] = None
        refundable_period_ends_at: Optional[datetime] = None

        def parse(self):
            if isinstance(self.refundable_period_starts_at, str):
                self.refundable_period_starts_at = datetime.fromisoformat(self.refundable_period_starts_at)
            if isinstance(self.refundable_period_ends_at, str):
                self.refundable_period_ends_at = datetime.fromisoformat(self.refundable_period_ends_at)

    @dataclass
    class Relationships(AsobiticketData.Relationships):
        act: Optional[Act] = None
        seat: Optional[Seat] = None
        seat_plan_choices: Optional[list[SeatPlanChoice]] = None
        fees: Any = None
        estimated_fees: Any = None
        resale_listing_instances: Any = None
        refunds: Any = None

    @dataclass
    class Backlinks(AsobiticketData.Backlinks):
        entry: list[Entry] = field(default_factory=list)

    attributes: Attributes
    relationships: Relationships
    backlinks: Backlinks

    def __repr__(self):
        act_name = self.relationships.act.name
        seat_type = self.relationships.seat.type

        return f"{act_name} {seat_type} {self.attributes.amount}"


class Entry(AsobiticketData):
    """응모 정보.

    특정한 투어의 특정한 접수기간(Tour-Reception)에 종속되며, 한 번의 응모에 여러 개의 응모 선택지(Choice)를 가질 수 있다.
    예를 들면 하나의 공연에서 SP라운지-일반지정석-착석지정석에 순서대로 응모하거나, 일반지정석-입석-시야가 가려지는 좌석 순서대로
    응모하는 등의 경우이다.

    응모 선택지가 여러개인 경우, 응모 순서는 Choice.position 변수에 따른다.
    """
    type = "entry"

    @dataclass
    class Attributes(AsobiticketData.Attributes):
        entry_type: str = ""
        entry_number: str = ""
        created_at: datetime = DEFAULT_DATETIME
        status: str = ""
        amount: Optional[int] = None
        amount_estimated: Optional[int] = None
        payment_deadline_at: Optional[datetime] = None
        allow_payment_method_change: Optional[bool] = None
        serial_code: Optional[str] = None

        def parse(self):
            if isinstance(self.created_at, str):
                self.created_at = datetime.fromisoformat(self.created_at)
            if isinstance(self.payment_deadline_at, str):
                self.payment_deadline_at = datetime.fromisoformat(self.payment_deadline_at)

    @dataclass
    class Relationships(AsobiticketData.Relationships):
        reception: Optional[Reception] = None
        payment_method: Optional[PaymentMethod] = None
        original_payment_method: Optional[PaymentMethod] = None
        ticket_reception_method: Optional[TicketReceptionMethod] = None
        payment_fee: Any = None
        estimated_payment_fee: Any = None
        identity_verification: Any = None
        choices: Optional[list[Choice]] = None
        fees: Any = None
        estimated_fees: Any = None
        payments: Any = None

    attributes: Attributes
    relationships: Relationships

    rel_tour: Tour
    rel_act: Act

    def __repr__(self):
        tour_name = self.rel_tour.attributes.name if self.rel_tour is not None else ""
        act_name = self.rel_act.attributes.name if self.rel_act is not None else ""
        reception_name = self.relationships.reception.attributes.name if isinstance(self.relationships.reception, Reception) else ""

        return f"{tour_name} {act_name} {reception_name}"


for cls in AsobiticketData.__subclasses__():
    TYPE_CLASS_MAPPING[cls.type] = cls
