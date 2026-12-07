from django.db import migrations


DEPARTMENTS = [
    "Block Development Officer (Panchayati Raj)",
    "Tehsildar (Revenue)",
    "Superintendent Of Police (Police)",
    "CEO, TPWODL",
    "CDMO (Chief District Medical Office)",
    "DSWO (District Social Welfare Office)",
    "CSO (Civil Supplies Office)",
    "DEO (District Education Officer)",
    "CDVO (Chief District Veterniary Officer)",
    "CDAO (Chief District Agricultural Officer)",
    "EIC/Chief Engineer(  R.W. Circle, Bhawanipatna)",
    "DSSO (District Social Security Office)",
    "DFO, Forest (Divisional Forest Office)",
    "DWO (District Welfare Office)",
    "DLC (Divisional Labour Commissioner)",
    "R&B Division (Roads & Building Division)",
    "NH Division",
    "Registrar, Kalahandi University",
    "DRCS (Deputy Registrar Of Cooperative Societies)",
    "Superintendent Of Excise",
    "RTO (Regional Transport Office)",
    "District Culture Office",
    "Treasury Officer",
    "Chief Construction Engineer Ce&Bm, Tel Basin, Bhawanipatna",
    "Minor Irrigation",
    "Additional Chief Engineer, Ph Circle Bhawanipatna.",
    "Additional Chief Engineer, Western Irrigation Circle, Bhawanipatna",
    "Court/Law",
    "Assistant Auditor General, Co-Operative Societies, Kalahandi",
    "Dean And Principal, Saheed Rendo Majhi Medical College And Hospital",
    "Deputy Commissioner Of Commercial Tax, Kalahandi Circle, Bhawanipatna",
    "Deputy Director, Geology, Ground Water Development Division, Bhawanipatna",
    "Deputy Director Of Horticulture, Bhawanipatna",
    "Deputy Director Of Mines, Kalahandi Circle, Bhawanipatna",
    "Principal, Government College Of Engineering, Kalahandi, Bhawanipatna",
    "Registrar, Civil Court, Bhawanipatna",
    "Special Land Acquisition Officer, Lanjigarh Road- Junagarh Rail Link Project, Bhawanipatna",
    "Superintendent, District Jail, Bhawanipatna",
    "Superintending Engineer, Kalahandi Irrigation Division, Bhawanipatna",
    "PA, Itda (Integrated Tribal Development Agency)",
    "Kutia Kandha Development Agency (Kkda)",
    "Rural Development",
    "Rural Water Supply And Sanitation",
    "Handloom Textiles & Handicrafts",
    "District Skill Development-Cum-Employment Office, Kalahandi Under The Directorate Of Skill Development-Cum-Employment  Odisha, Bhubaneswar (Sdte Deptt)",
    "District Child Protection Unit",
    "Sports",
    "Tourism",
    "Fisheries & Animal Resource",
    "District Planning And Statistics Office",
    "Watersheds",
    "District E-Governance",
    "District Industries Centre(Dic), Kalahandi Under Msme Department",
    "DSR, Kalahandi",
    "D.I.P.R.O., Kalahandi",
    "EO, Bhawanipatna Municipality",
    "EO, NAC JUNAGARH",
    "EO, NAC DHARAMGARH",
    "EO, NAC KESINGA",
    "District Homoeopathy Medical Officer, Bhawanipatna Circle, Kalahandi",
    "Working Plans Division, Bhawanipatna",
    "Unknown",
]

SPECIAL_ROLES = [
    ("wordcloud_viewer", "Can view word cloud analytics"),
    ("ai_chat_viewer", "Can view AI chat interface"),
    ("user_management", "Can manage users and roles"),
    ("admin", "Full administrative access"),
]


def populate_roles(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')

    # Create departmental roles
    for dept in DEPARTMENTS:
        Role.objects.get_or_create(
            name=dept,
            defaults={
                'description': f'Department: {dept}',
                'is_departmental': True,
            }
        )

    # Create special roles
    for role_name, description in SPECIAL_ROLES:
        Role.objects.get_or_create(
            name=role_name,
            defaults={
                'description': description,
                'is_departmental': False,
            }
        )


def reverse_populate_roles(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    # Only delete roles we created
    all_role_names = DEPARTMENTS + [r[0] for r in SPECIAL_ROLES]
    Role.objects.filter(name__in=all_role_names).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0002_role_userrole'),
    ]

    operations = [
        migrations.RunPython(populate_roles, reverse_populate_roles),
    ]
