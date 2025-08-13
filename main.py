import subprocess # --- تمت الإضافة: لاستدعاء سكربت خارجي
from clickhouse_driver import Client
from clickhouse_driver.errors import ServerException

# --- إعدادات الاتصال ---
# قم بتعبئة هذه البيانات بمعلومات حسابك في ClickHouse Cloud
# يمكنك العثور على الـ Host في لوحة تحكم الخدمة الخاصة بك (ينتهي بـ .clickhouse.cloud)
CLICKHOUSE_HOST = "l5bxi83or6.eu-central-1.aws.clickhouse.cloud"
CLICKHOUSE_USER = "default"
CLICKHOUSE_PASSWORD = "8aJlVz_A2L4On"
DATABASE_NAME = 'default' # اسم قاعدة البيانات التي تريد العمل عليها

# --- إعدادات الجدول ---
# --- تم التعديل: تم تغيير اسم الجدول حسب الطلب ---
# !!! تحذير مهم: اسم "CLICKHOUSE_TABLES" هو اسم جدول نظامي في كليكهاوس.
# !!! يوصى بشدة باستخدام اسم آخر (مثل ACCOUNTS أو USER_CONFIGS) لتجنب أي تعارضات محتملة.
TABLE_NAME = 'CLICKHOUSE_TABLES'
EXTERNAL_SCRIPT_NAME = 'creat_clickhouse.py' # --- تمت الإضافة: اسم السكربت الخارجي الذي سيتم تشغيله

def create_table_if_not_exists(client: Client):
    """
    يتحقق من وجود الجدول، وإذا لم يكن موجودًا، يقوم بإنشائه بالهيكل المطلوب.
    """
    try:
        # 1. التحقق من وجود الجدول
        print(f"Checking if table '{DATABASE_NAME}.{TABLE_NAME}' exists...")
        result = client.execute(f"EXISTS TABLE {DATABASE_NAME}.{TABLE_NAME}")
        
        if result[0][0] == 1:
            print(f"Table '{DATABASE_NAME}.{TABLE_NAME}' already exists. No action needed.")
            return True

        # --- تم التعديل: إنشاء قائمة الأعمدة بالهيكل الجديد ---
        print("\nTable does not exist. Preparing to create it with the new structure...")

        # 2. إنشاء قائمة الأعمدة المطلوبة
        # أولاً، الأعمدة الثابتة
        fixed_columns = [
            "CLICKHOUSE_MAIL String",
            "CLICKHOUSE_MAIL_PASS String",
            "CLICKHOUSE_HOST String",
            "CLICKHOUSE_PASSWORD String"
        ]
        
        # ثانياً، الأعمدة الديناميكية للرموز (symbol1 to symbol50)
        symbol_columns = [f"symbol{i} String" for i in range(1, 51)]
        
        # دمج القائمتين للحصول على كل تعريفات الأعمدة
        all_columns_definitions = fixed_columns + symbol_columns
        columns_sql = ",\n  ".join(all_columns_definitions)

        # 3. بناء جملة SQL الكاملة لإنشاء الجدول
        create_table_query = f"""
        CREATE TABLE {DATABASE_NAME}.{TABLE_NAME} (
          {columns_sql}
        )
        ENGINE = MergeTree()
        ORDER BY (symbol1)
        """
        
        print("Executing CREATE TABLE statement...")
        
        # 4. تنفيذ الأمر
        client.execute(create_table_query)
        
        print(f"\nSuccessfully created table '{DATABASE_NAME}.{TABLE_NAME}' in database '{DATABASE_NAME}'.")
        return True

    except ServerException as e:
        print(f"An error occurred with ClickHouse server: {e}")
        return False
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return False

# --- دالة للتحقق من الصفوف وتشغيل السكربت (بدون تغيير) ---
def check_rows_and_run_script(client: Client):
    """
    يتحقق من عدد الصفوف في الجدول. إذا كان الجدول فارغًا، يقوم بتشغيل سكربت خارجي
    ويمرر له بيانات الاتصال بقاعدة البيانات.
    """
    try:
        print(f"\nChecking row count in table '{TABLE_NAME}'...")
        
        query = f"SELECT count() FROM {DATABASE_NAME}.{TABLE_NAME}"
        result = client.execute(query)
        
        row_count = result[0][0]
        print(f"Found {row_count} rows in the table.")
        
        if row_count == 0:
            print(f"Table is empty. Running external script: '{EXTERNAL_SCRIPT_NAME}'...")
            
            try:
                # --- بداية التعديل ---
                # سنمرر بيانات الاتصال بقاعدة البيانات كوسائط لسكربت creat_clickhouse.py
                # سيستقبلها السكربت ليتمكن من تخزين البيانات الجديدة
                print("Passing main database credentials to the script...")
                
                command_to_run = [
                    'python', 
                    EXTERNAL_SCRIPT_NAME,
                    CLICKHOUSE_HOST,      # الوسيط الأول (Argument 1)
                    CLICKHOUSE_USER,      # الوسيط الثاني (Argument 2)
                    CLICKHOUSE_PASSWORD   # الوسيط الثالث (Argument 3)
                ]
                
                # تشغيل السكربت مع الوسائط الجديدة
                run_result = subprocess.run(command_to_run, check=True, text=True, capture_output=True)
                print(f"Successfully executed '{EXTERNAL_SCRIPT_NAME}'.")
                print(f"Script output:\n{run_result.stdout}")
                # --- نهاية التعديل ---

            except FileNotFoundError:
                print(f"ERROR: The script '{EXTERNAL_SCRIPT_NAME}' was not found. Please make sure it's in the same directory.")
            except subprocess.CalledProcessError as e:
                print(f"ERROR: The script '{EXTERNAL_SCRIPT_NAME}' failed to execute correctly.")
                print(f"Return code: {e.returncode}")
                print(f"Output:\n{e.stdout}")
                print(f"Error Output:\n{e.stderr}")
            except Exception as e:
                print(f"An unexpected error occurred while running the external script: {e}")
        else:
            print("Table is not empty. No external script will be run.")

    except ServerException as e:
        print(f"An error occurred while counting rows: {e}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")

def main():
    """
    الدالة الرئيسية للاتصال وتنفيذ المنطق
    """
    print("--- Starting ClickHouse Setup Script ---")
    client = None
    try:
        client = Client(
            host=CLICKHOUSE_HOST,
            user=CLICKHOUSE_USER,
            password=CLICKHOUSE_PASSWORD,
            database=DATABASE_NAME,
            secure=True, 
            port=9440
        )
        
        print("Connection to ClickHouse Cloud successful.")
        
        table_exists_or_created = create_table_if_not_exists(client)
        
        if table_exists_or_created:
            check_rows_and_run_script(client)

    except Exception as e:
        print(f"Failed to connect to ClickHouse Cloud. Please check your credentials and host. Error: {e}")
    finally:
        if client:
            client.disconnect()
            print("\nConnection closed.")
        print("--- Script Finished ---")

if __name__ == "__main__":
    main()