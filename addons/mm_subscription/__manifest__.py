{
    'name': 'Abonnements Mobile Money',
    'version': '18.0.1.0.0',
    'summary': 'Gestion des abonnements payés via Orange Money, MVola et Airtel Money',
    'author': "O'nell Luciano RASAMIARISON",
    'category': 'Sales',
    'depends': ['base'],
    'data': [
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'views/subscription_views.xml',
    ],
    'application': True,
    'license': 'LGPL-3',
}
