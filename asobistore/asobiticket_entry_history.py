from dataclasses import dataclass, field, fields, is_dataclass, Field
from datetime import datetime, date
from typing import Any, Optional, overload

TYPE_CLASS_MAPPING: dict[str, type[AsobiticketData]] = {}

DEFAULT_DATE_STR = "2026-06-06"
DEFAULT_DATETIME_STR = "2026-06-06T23:59:59.999+09:00"
DEFAULT_DATE = date.strptime(DEFAULT_DATE_STR, "%Y-%m-%d")
DEFAULT_DATETIME = datetime.fromisoformat(DEFAULT_DATETIME_STR)


# region Class definitions


class AsobiticketData:
    """아소비티켓 데이터들의 base class"""
    id: str
    type: str

    class Attributes:
        pass

    class Relationships:
        pass

    class Metadata:
        pass

    class Backrefs:
        pass

    attributes: Attributes
    relationships: Relationships
    meta: Metadata
    backrefs: Backrefs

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

        target_cls = TYPE_CLASS_MAPPING[data["type"]]
        instance = target_cls()
        instance.id = data["id"]

        instance.attributes = _build_from_dict(instance.Attributes, data.get("attributes", {}))
        instance.relationships = _build_from_dict(instance.Relationships, data.get("relationships", {}))
        instance.meta = _build_from_dict(instance.Metadata, data.get("meta", {}))
        instance.backrefs = instance.Backrefs()

        return instance


# Leaf types: has no forward-relationships.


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
    class Backrefs(AsobiticketData.Backrefs):
        choice: list[Choice] = field(default_factory=list)

    attributes: Attributes
    backrefs: Backrefs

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

    attributes: Attributes

    def __repr__(self):
        return self.attributes.description


# Branches: has forward-relationships.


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

    @dataclass
    class Relationships(AsobiticketData.Relationships):
        notices: list[Notice] = field(default_factory=list)

    @dataclass
    class Backrefs(AsobiticketData.Backrefs):
        entry: list[Entry] = field(default_factory=list)

    attributes: Attributes
    relationships: Relationships
    backrefs: Backrefs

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

    @dataclass
    class Relationships(AsobiticketData.Relationships):
        cover_image: Optional[Image] = None

    @dataclass
    class Backrefs(AsobiticketData.Backrefs):
        tour: list[Tour] = field(default_factory=list)

    attributes: Attributes
    relationships: Relationships
    backrefs: Backrefs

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
    class Backrefs(AsobiticketData.Backrefs):
        reception: list[Reception] = field(default_factory=list)

    attributes: Attributes
    relationships: Relationships
    backrefs: Backrefs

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
    class Backrefs(AsobiticketData.Backrefs):
        choice: list[Choice] = field(default_factory=list)

    attributes: Attributes
    relationships: Relationships
    backrefs: Backrefs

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

    @dataclass
    class Relationships(AsobiticketData.Relationships):
        tour: Optional[Tour] = None
        resale_act: Optional[Act] = None
        cover_image: Optional[Image] = None
        acts: Optional[list[Act]] = None
        payment_methods: Optional[list[PaymentMethod]] = None
        ticket_reception_methods: Optional[list[TicketReceptionMethod]] = None

    @dataclass
    class Backrefs(AsobiticketData.Backrefs):
        entry: list[Entry] = field(default_factory=list)

    attributes: Attributes
    relationships: Relationships
    backrefs: Backrefs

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
    class Backrefs(AsobiticketData.Backrefs):
        entry: list[Entry] = field(default_factory=list)

    attributes: Attributes
    relationships: Relationships
    backrefs: Backrefs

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


# endregion


# region Helper functions


@overload
def _build_from_dict(target_cls: type[AsobiticketData.Attributes], data: dict[str, str]) -> AsobiticketData.Attributes:
    ...
@overload
def _build_from_dict(target_cls: type[AsobiticketData.Relationships], data: dict[str, str]) -> AsobiticketData.Relationships:
    ...
@overload
def _build_from_dict(target_cls: type[AsobiticketData.Metadata], data: dict[str, str]) -> AsobiticketData.Metadata:
    ...


def _build_from_dict(target_cls: type, data: dict[str, str]) -> object:
    if not isinstance(data, dict):
        raise TypeError("data should be a dict.")

    instance = target_cls()
    # todo: cache fields map for performance if necessary.
    fields_map: dict[str, Field[Any]]
    if is_dataclass(instance):
        fields_map = dict((i.name, i) for i in fields(instance))
    else:
        fields_map = {}

    for k, v in data.items():
        if k in fields_map:
            # trivial case
            if v is None:
                setattr(instance, k, None)
            # forced by the user
            elif fields_map[k].metadata.get("as_string", False):
                setattr(instance, k, v)
            # check if the annotated type is date or datetime
            elif fields_map[k].type is date or fields_map[k].type is Optional[date]:
                setattr(instance, k, datetime.strptime(v, "%Y-%m-%d").date())
            elif fields_map[k].type is datetime or fields_map[k].type is Optional[datetime]:
                setattr(instance, k, datetime.fromisoformat(v))
            # default
            else:
                setattr(instance, k, v)
        else:
            # todo: add warning (key not found in class definition)
            pass

    return instance


def _resolve_ref(data: dict | AsobiticketData, pool: dict[str, AsobiticketData]):
    if isinstance(data, AsobiticketData):
        return data

    if not isinstance(data, dict):
        raise TypeError("data should be a dict.")

    if "id" not in data:
        raise ValueError("id not found in data.")

    if data["id"] not in pool:
        return data

    return pool[data["id"]]


def update_relationships(instance: AsobiticketData, pool: dict[str, AsobiticketData]):
    """id만 저장되어 있는 relationships attributes를 실제 데이터 객체로 연결한다."""

    if not isinstance(instance, AsobiticketData):
        raise TypeError("instance should be an AsobiticketData.")

    if not isinstance(pool, dict):
        raise TypeError("pool should be a dict.")

    rel = instance.relationships

    for k in vars(rel):
        """JSON 데이터에서 relationships는 다음과 같은 형태를 갖는다.

        "relationships": {
            "rel1": {},
            "rel2": {
                "data": null
            }, 
            "rel3": {
                "data": {
                    "id": "uuid"
                    "type": "type_string"
                },
            },
            "rel4": {
                "data": [
                    {
                        "id": "uuid"
                        "type": "type_string"
                    },
                    ...
                ]
            },
        },
        """

        v = getattr(rel, k)

        # None이거나 이미 다른 객체에 연결된 경우 건너뛴다.
        if v is None or isinstance(v, AsobiticketData):
            continue

        # list면 중간에 연결되지 않은 객체가 있는지 찾아서 업데이트한다.
        if isinstance(v, list):
            if any(map(lambda item: isinstance(item, dict), v)):
                new_v = [item if isinstance(item, AsobiticketData) else _resolve_ref(item, pool) for item in v]
                setattr(rel, k, new_v)
            continue

        # 이 지점에서 v는 {} 또는 {"data":...} 이어야 한다.
        if not isinstance(v, dict):
            raise TypeError("data should be a dict.")

        # {} 처리
        if len(v) == 0:
            setattr(rel, k, None)
            continue

        if "data" not in v:
            raise ValueError("data not found in a dict.")

        data = v["data"]

        # data는 None이거나, dict 이거나, list[dict] 이어야 함.
        if data is None:
            setattr(rel, k, None)
            continue

        if isinstance(data, dict):
            setattr(rel, k, _resolve_ref(data, pool))
            continue

        if isinstance(data, list):
            new_v = [_resolve_ref(item, pool) for item in data]
            setattr(rel, k, new_v)
            continue

        raise TypeError("data should be dict or list.")


def _append_backref(ref_instance: AsobiticketData, backref_instance: AsobiticketData):
    """역참조를 추가한다.

    | ref_instance.references.ref == backref_instance
    | backref_instance.backrefs.type == list[ref_instance]
    """

    # todo: ref_instance.references 중 실제로 backref_instance가 링크되어 있는지 검증하는 로직 추가 (현재는 그냥 무조건 추가함)
    backrefs = backref_instance.backrefs
    backref_list: list[AsobiticketData] = getattr(backrefs, ref_instance.type, [])

    if ref_instance not in backref_list:
        backref_list.append(ref_instance)
        setattr(backrefs, ref_instance.type, backref_list)
    else:
        # 이미 추가되어 있다면 업데이트 할 필요가 없다.
        pass


def propagate_backrefs(instance: AsobiticketData):
    """연관 항목들에 역참조를 전파한다."""

    if not isinstance(instance, AsobiticketData):
        raise TypeError("instance should be an AsobiticketData.")

    rel = instance.relationships

    for k in vars(rel):
        v = getattr(rel, k)

        if isinstance(v, AsobiticketData):
            _append_backref(instance, v)

        elif isinstance(v, list):
            [_append_backref(instance, item) for item in v if isinstance(item, AsobiticketData)]


for cls in AsobiticketData.__subclasses__():
    TYPE_CLASS_MAPPING[cls.type] = cls

# endregion
