from coze_coding_dev_sdk.database import Base

from typing import Optional
import datetime
import decimal

from sqlalchemy import BigInteger, Boolean, Column, Date, DateTime, Double, Index, Integer, Numeric, PrimaryKeyConstraint, String, Table, Text, Time, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB, OID
from sqlalchemy.orm import Mapped, mapped_column

class BankTransactions(Base):
    __tablename__ = 'bank_transactions'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='bank_transactions_pkey'),
        UniqueConstraint('transaction_id', name='bank_transactions_transaction_id_key'),
        Index('idx_bank_transactions_amount', 'amount'),
        Index('idx_bank_transactions_date', 'transaction_date'),
        Index('idx_bank_transactions_status', 'match_status')
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    transaction_id: Mapped[str] = mapped_column(String(100), nullable=False)
    amount: Mapped[decimal.Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    transaction_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    account_number: Mapped[Optional[str]] = mapped_column(String(50))
    account_name: Mapped[Optional[str]] = mapped_column(String(200))
    transaction_type: Mapped[Optional[str]] = mapped_column(String(50))
    balance: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2))
    transaction_time: Mapped[Optional[datetime.time]] = mapped_column(Time)
    value_date: Mapped[Optional[datetime.date]] = mapped_column(Date)
    counterparty_account: Mapped[Optional[str]] = mapped_column(String(50))
    counterparty_name: Mapped[Optional[str]] = mapped_column(String(200))
    counterparty_bank: Mapped[Optional[str]] = mapped_column(String(200))
    summary: Mapped[Optional[str]] = mapped_column(Text)
    reference_no: Mapped[Optional[str]] = mapped_column(String(100))
    match_status: Mapped[Optional[str]] = mapped_column(String(50), server_default=text("'unmatched'::character varying"))
    matched_voucher_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    import_batch: Mapped[Optional[str]] = mapped_column(String(50))
    import_source: Mapped[Optional[str]] = mapped_column(String(50))
    academic_year: Mapped[Optional[str]] = mapped_column(String(20))
    created_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(True), server_default=text('now()'))


class Expenses(Base):
    __tablename__ = 'expenses'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='expenses_pkey'),
        Index('idx_expenses_category', 'category'),
        Index('idx_expenses_date', 'expense_date'),
        Index('idx_expenses_department', 'department'),
        {'comment': '学校支出记录表'}
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False, comment='支出类别')
    amount: Mapped[decimal.Decimal] = mapped_column(Numeric(12, 2), nullable=False, comment='支出金额')
    expense_date: Mapped[datetime.date] = mapped_column(Date, nullable=False, comment='支出日期')
    description: Mapped[Optional[str]] = mapped_column(Text, comment='支出说明')
    department: Mapped[Optional[str]] = mapped_column(String(100), server_default=text("'财务处'::character varying"), comment='支出部门')
    payment_method: Mapped[Optional[str]] = mapped_column(String(50), server_default=text("'银行转账'::character varying"), comment='支付方式')
    vendor: Mapped[Optional[str]] = mapped_column(String(200), comment='供应商/收款方')
    invoice_no: Mapped[Optional[str]] = mapped_column(String(100), comment='发票号码')
    approver: Mapped[Optional[str]] = mapped_column(String(50), comment='审批人')
    status: Mapped[Optional[str]] = mapped_column(String(20), server_default=text("'已支付'::character varying"), comment='状态')
    created_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime, server_default=text('CURRENT_TIMESTAMP'))
    updated_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime, server_default=text('CURRENT_TIMESTAMP'))


t_grade_summary_view = Table(
    'grade_summary_view', Base.metadata,
    Column('academic_year', String(20)),
    Column('semester', String(10)),
    Column('grade', String(50)),
    Column('student_count', BigInteger),
    Column('total_receivable', Numeric),
    Column('total_paid', Numeric),
    Column('total_balance', Numeric),
    Column('total_discount', Numeric),
    Column('settled_count', BigInteger),
    Column('unpaid_count', BigInteger),
    Column('overpaid_count', BigInteger)
)


class HealthCheck(Base):
    __tablename__ = 'health_check'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='health_check_pkey'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    updated_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(True), server_default=text('now()'))


class ManualPayments(Base):
    __tablename__ = 'manual_payments'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='manual_payments_pkey'),
        Index('idx_manual_payments_matched_method', 'matched_method'),
        Index('manual_payments_academic_year_idx', 'academic_year'),
        Index('manual_payments_fee_type_idx', 'fee_type'),
        Index('manual_payments_payment_date_idx', 'payment_date'),
        Index('manual_payments_student_no_idx', 'student_no'),
        {'comment': '人工缴费记录表'}
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_no: Mapped[str] = mapped_column(String(50), nullable=False, comment='学号')
    student_name: Mapped[str] = mapped_column(String(100), nullable=False, comment='学生姓名')
    fee_type: Mapped[str] = mapped_column(String(50), nullable=False, comment='费用类型: tuition/accommodation/meal/materials')
    amount: Mapped[decimal.Decimal] = mapped_column(Numeric(15, 2), nullable=False, comment='缴费金额')
    payment_method: Mapped[str] = mapped_column(String(50), nullable=False, comment='缴费方式: cash/wechat/alipay/bank_transfer')
    payment_date: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, comment='缴费日期')
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False, comment='学年')
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('now()'))
    class_name: Mapped[Optional[str]] = mapped_column(String(50), comment='班级名称')
    receiver: Mapped[Optional[str]] = mapped_column(String(100), comment='收款人')
    receipt_no: Mapped[Optional[str]] = mapped_column(String(100), comment='收据号')
    remarks: Mapped[Optional[str]] = mapped_column(Text, comment='备注')
    updated_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(True))
    screenshot_url: Mapped[Optional[str]] = mapped_column(Text)
    matched_method: Mapped[Optional[str]] = mapped_column(String(50))
    confidence_score: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(3, 2))


class PaymentRoster(Base):
    __tablename__ = 'payment_roster'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='payment_roster_pkey'),
        Index('idx_roster_category', 'student_category'),
        Index('idx_roster_grade', 'grade'),
        Index('idx_roster_status', 'payment_status'),
        Index('idx_roster_year_semester', 'academic_year', 'semester')
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    semester: Mapped[str] = mapped_column(String(10), nullable=False)
    student_name: Mapped[str] = mapped_column(String(100), nullable=False)
    student_no: Mapped[Optional[str]] = mapped_column(String(50))
    grade: Mapped[Optional[str]] = mapped_column(String(50))
    class_name: Mapped[Optional[str]] = mapped_column(String(50))
    tuition_receivable: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2), server_default=text('0'))
    materials_receivable: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2), server_default=text('0'))
    meal_receivable: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2), server_default=text('0'))
    accommodation_receivable: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2), server_default=text('0'))
    total_receivable: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2), server_default=text('0'))
    jiangsu_paid: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2), server_default=text('0'))
    system_paid: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2), server_default=text('0'))
    pos_paid: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2), server_default=text('0'))
    cash_paid: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2), server_default=text('0'))
    nongshang_paid: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2), server_default=text('0'))
    total_paid: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2), server_default=text('0'))
    balance: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2), server_default=text('0'))
    payment_status: Mapped[Optional[str]] = mapped_column(String(20), server_default=text("'欠费'::character varying"))
    student_category: Mapped[Optional[str]] = mapped_column(String(50), server_default=text("'一般学生'::character varying"))
    category_tags: Mapped[Optional[str]] = mapped_column(Text)
    discount_amount: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2), server_default=text('0'))
    adjusted_receivable: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(10, 2), server_default=text('0'))
    special_mark: Mapped[Optional[str]] = mapped_column(String(100))
    remarks: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(True), server_default=text('now()'))
    updated_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(True), server_default=text('now()'))


class PendingReconciliation(Base):
    __tablename__ = 'pending_reconciliation'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='pending_reconciliation_pkey'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)
    student_name: Mapped[str] = mapped_column(String(50), nullable=False)
    amount: Mapped[decimal.Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    source_type_name: Mapped[Optional[str]] = mapped_column(String(50))
    student_no: Mapped[Optional[str]] = mapped_column(String(50))
    class_name: Mapped[Optional[str]] = mapped_column(String(50))
    grade: Mapped[Optional[str]] = mapped_column(String(20))
    payment_time: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime)
    fee_type: Mapped[Optional[str]] = mapped_column(String(50))
    voucher_no: Mapped[Optional[str]] = mapped_column(String(100))
    voucher_url: Mapped[Optional[str]] = mapped_column(Text)
    voucher_data: Mapped[Optional[dict]] = mapped_column(JSONB)
    status: Mapped[Optional[str]] = mapped_column(String(20), server_default=text("'pending'::character varying"))
    matched_bank_id: Mapped[Optional[int]] = mapped_column(Integer)
    match_confidence: Mapped[Optional[decimal.Decimal]] = mapped_column(Numeric(5, 2))
    operator_name: Mapped[Optional[str]] = mapped_column(String(50))
    verified_by: Mapped[Optional[str]] = mapped_column(String(50))
    academic_year: Mapped[Optional[str]] = mapped_column(String(20), server_default=text("'2025-2026'::character varying"))
    semester: Mapped[Optional[str]] = mapped_column(String(10), server_default=text("'秋'::character varying"))
    created_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime, server_default=text('CURRENT_TIMESTAMP'))
    updated_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime, server_default=text('CURRENT_TIMESTAMP'))
    notes: Mapped[Optional[str]] = mapped_column(Text)


t_pg_stat_statements = Table(
    'pg_stat_statements', Base.metadata,
    Column('userid', OID),
    Column('dbid', OID),
    Column('toplevel', Boolean),
    Column('queryid', BigInteger),
    Column('query', Text),
    Column('plans', BigInteger),
    Column('total_plan_time', Double(53)),
    Column('min_plan_time', Double(53)),
    Column('max_plan_time', Double(53)),
    Column('mean_plan_time', Double(53)),
    Column('stddev_plan_time', Double(53)),
    Column('calls', BigInteger),
    Column('total_exec_time', Double(53)),
    Column('min_exec_time', Double(53)),
    Column('max_exec_time', Double(53)),
    Column('mean_exec_time', Double(53)),
    Column('stddev_exec_time', Double(53)),
    Column('rows', BigInteger),
    Column('shared_blks_hit', BigInteger),
    Column('shared_blks_read', BigInteger),
    Column('shared_blks_dirtied', BigInteger),
    Column('shared_blks_written', BigInteger),
    Column('local_blks_hit', BigInteger),
    Column('local_blks_read', BigInteger),
    Column('local_blks_dirtied', BigInteger),
    Column('local_blks_written', BigInteger),
    Column('temp_blks_read', BigInteger),
    Column('temp_blks_written', BigInteger),
    Column('shared_blk_read_time', Double(53)),
    Column('shared_blk_write_time', Double(53)),
    Column('local_blk_read_time', Double(53)),
    Column('local_blk_write_time', Double(53)),
    Column('temp_blk_read_time', Double(53)),
    Column('temp_blk_write_time', Double(53)),
    Column('wal_records', BigInteger),
    Column('wal_fpi', BigInteger),
    Column('wal_bytes', Numeric),
    Column('jit_functions', BigInteger),
    Column('jit_generation_time', Double(53)),
    Column('jit_inlining_count', BigInteger),
    Column('jit_inlining_time', Double(53)),
    Column('jit_optimization_count', BigInteger),
    Column('jit_optimization_time', Double(53)),
    Column('jit_emission_count', BigInteger),
    Column('jit_emission_time', Double(53)),
    Column('jit_deform_count', BigInteger),
    Column('jit_deform_time', Double(53)),
    Column('stats_since', DateTime(True)),
    Column('minmax_stats_since', DateTime(True))
)


t_pg_stat_statements_info = Table(
    'pg_stat_statements_info', Base.metadata,
    Column('dealloc', BigInteger),
    Column('stats_reset', DateTime(True))
)


class Students(Base):
    __tablename__ = 'students'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='students_pkey'),
        Index('students_class_name_idx', 'class_name'),
        Index('students_grade_idx', 'grade'),
        Index('students_name_idx', 'name')
    )

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    avatar: Mapped[Optional[str]] = mapped_column(String(255))
    class_name: Mapped[Optional[str]] = mapped_column(String(50))
    grade: Mapped[Optional[str]] = mapped_column(String(20))
    gender: Mapped[Optional[str]] = mapped_column(String(10))
    age: Mapped[Optional[int]] = mapped_column(BigInteger)
    contact: Mapped[Optional[str]] = mapped_column(String(100))
    created_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(True))
    updated_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(True))


t_unmatched_transactions = Table(
    'unmatched_transactions', Base.metadata,
    Column('id', BigInteger),
    Column('transaction_id', String(100)),
    Column('account_number', String(50)),
    Column('account_name', String(200)),
    Column('transaction_type', String(50)),
    Column('amount', Numeric(10, 2)),
    Column('balance', Numeric(10, 2)),
    Column('transaction_date', Date),
    Column('transaction_time', Time),
    Column('value_date', Date),
    Column('counterparty_account', String(50)),
    Column('counterparty_name', String(200)),
    Column('counterparty_bank', String(200)),
    Column('summary', Text),
    Column('reference_no', String(100)),
    Column('match_status', String(50)),
    Column('matched_voucher_id', BigInteger),
    Column('import_batch', String(50)),
    Column('import_source', String(50)),
    Column('academic_year', String(20)),
    Column('created_at', DateTime(True))
)


t_unmatched_transfers = Table(
    'unmatched_transfers', Base.metadata,
    Column('id', Integer),
    Column('student_no', String(50)),
    Column('student_name', String(100)),
    Column('class_name', String(50)),
    Column('fee_type', String(50)),
    Column('amount', Numeric(15, 2)),
    Column('payment_method', String(50)),
    Column('payment_date', DateTime(True)),
    Column('receiver', String(100)),
    Column('receipt_no', String(100)),
    Column('remarks', Text),
    Column('academic_year', String(20)),
    Column('created_at', DateTime(True)),
    Column('updated_at', DateTime(True)),
    Column('screenshot_url', Text),
    Column('matched_method', String(50)),
    Column('confidence_score', Numeric(3, 2)),
    Column('suggested_student_name', String(100)),
    Column('suggested_class', String(50))
)


t_unpaid_students_view = Table(
    'unpaid_students_view', Base.metadata,
    Column('academic_year', String(20)),
    Column('semester', String(10)),
    Column('grade', String(50)),
    Column('class_name', String(50)),
    Column('student_name', String(100)),
    Column('student_category', String(50)),
    Column('total_receivable', Numeric(10, 2)),
    Column('total_paid', Numeric(10, 2)),
    Column('balance', Numeric(10, 2)),
    Column('discount_amount', Numeric(10, 2)),
    Column('adjusted_receivable', Numeric(10, 2)),
    Column('payment_status', String(20))
)
