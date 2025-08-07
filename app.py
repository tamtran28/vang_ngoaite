import streamlit as st
import pandas as pd
import numpy as np
import os
import io

# --- PHẦN 1: CÁC HÀM XỬ LÝ DỮ LIỆU ---
# Đóng gói logic của bạn vào các hàm để code sạch sẽ và dễ quản lý

def load_data(uploaded_files):
    """Hàm này đọc một hoặc nhiều file được tải lên và ghép chúng lại."""
    if not uploaded_files:
        return pd.DataFrame()
    
    all_dfs = []
    for f in uploaded_files:
        try:
            # Đọc file từ bộ nhớ thay vì từ đĩa
            df = pd.read_excel(f)
            all_dfs.append(df)
        except Exception as e:
            st.error(f"Lỗi khi đọc file {f.name}: {e}")
            return pd.DataFrame()

    if not all_dfs:
        return pd.DataFrame()
        
    return pd.concat(all_dfs, ignore_index=True)


def process_tieuchi5(df_muc19):
    """Hàm xử lý logic cho Tiêu chí 5, nhận vào DataFrame Muc19."""
    df = df_muc19.copy()
    
    # (1) – (6)
    df['SOL'] = df['SOL_ID']
    df['ĐON_VI'] = df['SOL_DESC']
    df['CIF'] = df['CIF_ID']
    df['Tên KH'] = df['CUST_NAME']
    
    # (7) Phân loại giao dịch: P/S
    df['P/S'] = np.where(df['PURCHASED_AMOUNT'].fillna(0) != 0, 'P',
                         np.where(df['SOLD_AMOUNT'].fillna(0) != 0, 'S', ''))

    # (8) AMOUNT
    df['AMOUNT'] = np.where(df['P/S'] == 'P', df['PURCHASED_AMOUNT'],
                            np.where(df['P/S'] == 'S', df['SOLD_AMOUNT'], np.nan))

    # (9) Rate
    df['RATE'] = np.where(df['P/S'] == 'P', df['PURCHASED_RATE'],
                          np.where(df['P/S'] == 'S', df['SOLD_RATE'], np.nan))

    # (10) Treasury Rate
    df['TREASURY_RATE'] = np.where(df['P/S'] == 'P', df['TREASURY_BUY_RATE'],
                                   np.where(df['P/S'] == 'S', df['TREASURY_SELL_RATE'], np.nan))

    # (11) Quy đổi VND
    df['Quy đổi VND'] = df['VALUE_VND']

    # (12) TRANSACTION_NO (strip)
    df['TRANSACTION_NO'] = df['TRANSACTION_NO'].astype(str).str.strip()

    # (13) Maker
    df['MAKER'] = df['DEALER'].where(df['DEALER'].str.contains(r'\.') & ~df['DEALER'].str.contains("ROBOT", na=False), np.nan)

    # (14) Maker Date
    df['MAKER_DATE'] = pd.to_datetime(df['MAKER_DATE'], errors='coerce')

    # (15) Checker
    df['CHECKER'] = df['VERIFY_ID']

    # (16) Verify Date
    df['VERIFY_DATE'] = pd.to_datetime(df['VERIFY_DATE'], errors='coerce')

    # (17) Mục đích
    df['Mục đích'] = df['PURPOSE_OF_TRANSACTION']

    # (18) Transaction_type
    df['Transaction_type'] = df['TRANSACTION_TYPE']

    # (19) Kết quả Lãi/lỗ
    df['Kết quả Lãi/lỗ'] = df['KETQUA']

    # (20) Số tiền Lãi lỗ
    df['Số tiền Lãi lỗ'] = df['SOTIEN_LAI_LO']

    # (21) Loại tiền KQ
    df['Loại tiền KQ'] = df['KYQUY_NT']

    # (22) Số tiền KQ
    df['Số tiền KQ'] = df['LOAITIEN_KYQUY']

    # (23) GD lỗ > 100.000đ
    df['Số tiền Lãi lỗ'] = pd.to_numeric(df['Số tiền Lãi lỗ'], errors='coerce').fillna(0)
    df['GD lỗ > 100.000đ'] = np.where((df['Kết quả Lãi/lỗ'] == 'LO') &
                                      (df['Số tiền Lãi lỗ'].abs() >= 100000), 'X', '')

    # Lấy các cột cần xuất
    columns = [
        'SOL', 'ĐON_VI', 'CIF', 'Tên KH', 'DEAL_DATE', 'DUE_DATE', 'P/S', 'AMOUNT',
        'RATE', 'TREASURY_RATE', 'Quy đổi VND', 'TRANSACTION_NO', 'MAKER', 'MAKER_DATE',
        'CHECKER', 'VERIFY_DATE', 'Mục đích', 'Transaction_type', 'Kết quả Lãi/lỗ',
        'Số tiền Lãi lỗ', 'Loại tiền KQ', 'Số tiền KQ', 'GD lỗ > 100.000đ'
    ]
    # Sửa lỗi TREASURY_BUY_RATE thành TREASURY_RATE
    columns[9] = 'TREASURY_RATE' 
    return df[columns]


def process_tieuchi6(df_baocao, df_muc21, df_muc22):
    """Hàm xử lý logic cho Tiêu chí 6."""
    df_tc6 = df_baocao.copy()

    # Tính chênh lệch thời gian
    df_tc6['TIME_DELAY'] = df_tc6['VERIFY_DATE'] - df_tc6['MAKER_DATE']

    # Hiển thị thời gian chậm trễ (chỉ những giao dịch trễ > 20 phút)
    df_tc6['GD duyệt trễ > 30p'] = df_tc6['TIME_DELAY'].apply(
        lambda x: str(x) if pd.notnull(x) and x > pd.Timedelta(minutes=30) else ''
    )
    
    # Chuẩn hóa Transaction_No
    df_tc6['TRANSACTION_NO_CLEAN'] = df_tc6['TRANSACTION_NO'].astype(str).str.strip()

    # Chuẩn hóa các file IT
    df_muc21['FRWRD_CNTRCT_NUM'] = df_muc21['FRWRD_CNTRCT_NUM'].astype(str).str.strip()
    df_muc22['TRAN_ID'] = df_muc22['TRAN_ID'].astype(str).str.strip()
    df_muc22['TRAN_DATE'] = pd.to_datetime(df_muc22['TRAN_DATE'], errors='coerce')

    # Điều kiện a
    cond_a = df_tc6['TRANSACTION_NO_CLEAN'].isin(df_muc21.loc[
        df_muc21['TREA_REF_NUM'].notna(), 'FRWRD_CNTRCT_NUM'
    ])

    # Điều kiện b
    merged_for_cond_b = df_tc6.merge(
        df_muc22[df_muc22['TREA_REF_NUM'].notna()],
        left_on=['TRANSACTION_NO_CLEAN', 'MAKER_DATE'],
        right_on=['TRAN_ID', 'TRAN_DATE'],
        how='left',
        indicator=True
    )
    cond_b = (merged_for_cond_b['_merge'] == 'both').values

    # Gộp 2 điều kiện
    df_tc6['GD Rate Request'] = np.where(cond_a | cond_b, 'X', '')
    df_tc6['GD CASH'] = df_tc6['Transaction_type'].str.upper().apply(lambda x: 'X' if x == 'CASH' else '')

    df_tc6['DEAL_DATE'] = pd.to_datetime(df_tc6['DEAL_DATE'])
    df_tc6['DUE_DATE'] = pd.to_datetime(df_tc6['DUE_DATE'])

    df_tc6['GD SPOT T0'] = df_tc6.apply(
        lambda row: 'X' if row['Transaction_type'].upper() == 'SPOT' and pd.notnull(row['DUE_DATE']) and pd.notnull(row['DEAL_DATE']) and (row['DUE_DATE'] - row['DEAL_DATE']).days == 0
        else '',
        axis=1
    )
    
    return df_tc6


# --- PHẦN 2: GIAO DIỆN NGƯỜI DÙNG STREAMLIT ---

st.set_page_config(layout="wide")
st.title("Ứng dụng phân tích dữ liệu Giao dịch ngoại tệ")

# --- Sidebar để tải file lên ---
with st.sidebar:
    st.header("Tải file dữ liệu")
    
    uploaded_muc19 = st.file_uploader(
        "1. Tải lên file Mục 19 (có thể chọn nhiều file)", 
        accept_multiple_files=True, 
        type=['xlsx'],
        key='muc19'
    )
    
    uploaded_muc21 = st.file_uploader(
        "2. Tải lên file Mục 21 (có thể chọn nhiều file)", 
        accept_multiple_files=True, 
        type=['xlsx'],
        key='muc21'
    )
    
    uploaded_muc22 = st.file_uploader(
        "3. Tải lên file Mục 22 (có thể chọn nhiều file)", 
        accept_multiple_files=True, 
        type=['xlsx'],
        key='muc22'
    )

    process_button = st.button("Bắt đầu xử lý", type="primary")


# --- Khu vực chính để xử lý và hiển thị ---
if process_button:
    # Kiểm tra đã tải đủ file chưa
    if not uploaded_muc19 or not uploaded_muc21 or not uploaded_muc22:
        st.warning("Vui lòng tải lên đầy đủ cả 3 loại file để bắt đầu xử lý.")
    else:
        # Tải dữ liệu từ các file đã upload
        with st.spinner("Đang tải dữ liệu từ các file..."):
            df_muc19 = load_data(uploaded_muc19)
            df_muc21 = load_data(uploaded_muc21)
            df_muc22 = load_data(uploaded_muc22)
        
        if df_muc19.empty or df_muc21.empty or df_muc22.empty:
            st.error("Một trong các loại file không có dữ liệu hoặc không thể đọc. Vui lòng kiểm tra lại.")
        else:
            # Xử lý Tiêu chí 5
            with st.spinner("Đang xử lý Tiêu chí 5..."):
                df_baocao_tc5 = process_tieuchi5(df_muc19)
            
            # Xử lý Tiêu chí 6
            with st.spinner("Đang xử lý Tiêu chí 6..."):
                df_baocao_tc6 = process_tieuchi6(df_baocao_tc5, df_muc21, df_muc22)
            
            st.success("Xử lý hoàn tất!")
            
            # Lưu kết quả vào session state để có thể tải xuống
            st.session_state['df_tc5'] = df_baocao_tc5
            st.session_state['df_tc6'] = df_baocao_tc6
            st.session_state['processed'] = True

# Hiển thị kết quả và nút tải xuống nếu đã xử lý xong
if 'processed' in st.session_state and st.session_state['processed']:
    st.header("Kết quả phân tích")
    
    # Chuẩn bị file Excel trong bộ nhớ để tải xuống
    output_buffer = io.BytesIO()
    with pd.ExcelWriter(output_buffer, engine='openpyxl') as writer:
        st.session_state['df_tc5'].to_excel(writer, sheet_name='tieuchi5', index=False)
        st.session_state['df_tc6'].to_excel(writer, sheet_name='tieuchi6', index=False)
    
    st.download_button(
        label="📥 Tải xuống Báo cáo Excel",
        data=output_buffer.getvalue(),
        file_name="bao_cao_ngoai_te.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    
    # Hiển thị kết quả trên các tab
    tab1, tab2 = st.tabs(["📊 Kết quả Tiêu chí 5", "📈 Kết quả Tiêu chí 6"])
    
    with tab1:
        st.subheader("Báo cáo Tiêu chí 5")
        st.dataframe(st.session_state['df_tc5'])
        
    with tab2:
        st.subheader("Báo cáo Tiêu chí 6")
        st.dataframe(st.session_state['df_tc6'])
