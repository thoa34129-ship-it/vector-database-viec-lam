from django.db import migrations

class Migration(migrations.Migration):

    dependencies = [
        ('cvs', '0001_initial'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            -- Thêm cột embedding vector(384) vào bảng user_cvs nếu chưa có
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_name = 'user_cvs' AND column_name = 'embedding'
                ) THEN
                    ALTER TABLE user_cvs ADD COLUMN embedding vector(384);
                END IF;
            END $$;
            """,
            reverse_sql="""
            -- Không xóa cột
            """
        ),
    ]
