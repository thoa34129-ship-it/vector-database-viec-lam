from django.db import migrations

class Migration(migrations.Migration):

    dependencies = [
        ('jobs', '0001_initial'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            -- Thêm cột posted_by_id, company_name, created_at vào bảng jobs nếu chưa có
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_name = 'jobs' AND column_name = 'posted_by_id'
                ) THEN
                    ALTER TABLE jobs ADD COLUMN posted_by_id INTEGER REFERENCES auth_user(id) ON DELETE SET NULL;
                END IF;

                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_name = 'jobs' AND column_name = 'company_name'
                ) THEN
                    ALTER TABLE jobs ADD COLUMN company_name TEXT;
                END IF;

                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_name = 'jobs' AND column_name = 'created_at'
                ) THEN
                    ALTER TABLE jobs ADD COLUMN created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP;
                END IF;
            END $$;

            -- Tạo sequence cho job_id để tự tăng khi đăng tin mới
            CREATE SEQUENCE IF NOT EXISTS jobs_job_id_seq;
            SELECT setval('jobs_job_id_seq', GREATEST(COALESCE(MAX(job_id), 1), 1),
                          COALESCE(MAX(job_id) >= 1, FALSE))
            FROM jobs;
            ALTER TABLE jobs ALTER COLUMN job_id SET DEFAULT nextval('jobs_job_id_seq');
            """,
            reverse_sql="""
            -- Không xóa cột để bảo toàn dữ liệu
            """
        ),
    ]
