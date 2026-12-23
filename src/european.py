"""Translate literal fragments only; never rewrite Clausewitz bindings."""
import re

LANGS = ('french', 'russian', 'spanish')
# English | French | Russian | Spanish. Dynamic values split phrases at runtime.
ROWS = '''Quick Trade|Commerce rapide|Быстрая торговля|Comercio rápido
Refresh|Actualiser|Обновить|Actualizar
More|Suite|Далее|Más
First|Début|В начало|Inicio
No matching empires|Aucun empire compatible|Нет подходящих империй|No hay imperios compatibles
Insufficient resources|Ressources insuffisantes|Недостаточно ресурсов|Recursos insuficientes
Nomads cannot offer Energy Credits or Minerals|Les nomades ne peuvent offrir ni crédits énergétiques ni minéraux|Кочевники не могут предлагать энергокредиты и минералы|Los nómadas no pueden ofrecer créditos energéticos ni minerales
Resource unavailable|Ressource indisponible|Ресурс недоступен|Recurso no disponible
Go to System|Voir le système|Показать систему|Ir al sistema
Go to Capital|Voir la capitale|Показать столицу|Ir a la capital
Instant|Immédiat|Разово|Único
Monthly ·|Par mois ·|Ежемесячно ·|Mensual ·
years|ans|лет|años
Sign Monthly Deal|Conclure un accord mensuel|Заключить соглашение|Firmar acuerdo mensual
Offer expired|Offre expirée|Предложение устарело|Oferta caducada
No trade was made. Check the offer again.|Aucun échange effectué. Vérifiez à nouveau l’offre.|Сделка не состоялась. Проверьте предложение.|No se realizó el intercambio. Revisa la oferta.
Active Deals|Accords en cours|Мои соглашения|Acuerdos activos
Quick Trade: Control Panel|Commerce rapide : réglages|Быстрая торговля: настройки|Comercio rápido: ajustes
Turn this edict off and on to reopen settings. Turning it off does not change your trade mode.|Désactivez puis réactivez cet édit pour rouvrir les réglages. Le mode choisi reste inchangé.|Отключите и снова включите указ, чтобы открыть настройки. Выбранный режим сохранится.|Desactiva y vuelve a activar este edicto para abrir los ajustes. El modo elegido se conserva.
Quick Trade · Settings|Commerce rapide · Réglages|Быстрая торговля · Настройки|Comercio rápido · Ajustes
View only|Consultation seule|Только просмотр|Solo consulta
Instant Transfer|Paiement immédiat|Разовый платёж|Pago único
Instant Transfer and Monthly Transfer|Paiements immédiats et mensuels|Разовые и ежемесячные платежи|Pagos únicos y mensuales
Experimental|Expérimental|Экспериментальная функция|Experimental
: Monthly transfers may contain settlement bugs or gameplay exploits.| : les paiements mensuels peuvent entraîner des erreurs de calcul ou des abus.|: возможны ошибки ежемесячных расчётов и злоупотребления.|: los pagos mensuales pueden dar lugar a errores de liquidación o abusos.
Current mode:|Mode actuel :|Текущий режим:|Modo actual:
Instant transfers include exchanges and gifts. Disabling monthly transfers does not cancel existing deals.|Les paiements immédiats incluent les échanges et les dons. Désactiver les paiements mensuels ne résilie pas les accords en cours.|Разовые платежи включают обмен и подарки. Отключение ежемесячных платежей не отменяет действующие соглашения.|Los pagos únicos incluyen intercambios y regalos. Desactivar los pagos mensuales no cancela los acuerdos vigentes.
Monthly Deals|Accords mensuels|Ежемесячные сделки|Acuerdos mensuales
Active:|En cours :|Действуют:|Activos:
Close|Fermer|Закрыть|Cerrar
Back to list|Retour à la liste|К списку|Volver a la lista
Monthly Deal ·|Accord mensuel ·|Ежемесячная сделка ·|Acuerdo mensual ·
Monthly Settlement|Bilan mensuel|Итоги за месяц|Liquidación mensual
Completed:|Terminés :|Завершено:|Completados:
Stopped:|Interrompus :|Прервано:|Interrumpidos:
Insufficient resources:|Ressources insuffisantes :|Недостаточно ресурсов:|Recursos insuficientes:
Storage full:|Stockage saturé :|Хранилище заполнено:|Almacén lleno:
Empire no longer exists|L’empire n’existe plus|Империя больше не существует|El imperio ya no existe
payments left|paiements restants|плат. осталось|pagos pendientes
Monthly offer:|Versement mensuel :|Отдаём в месяц:|Entrega mensual:
Monthly receipt:|Réception mensuelle :|Получаем в месяц:|Ingreso mensual:
Offer refused|Offre refusée|Предложение отклонено|Oferta rechazada
Monthly limit reached|Limite d’accords atteinte|Достигнут лимит соглашений|Límite de acuerdos alcanzado
Insufficient resources or storage|Ressources ou espace insuffisants|Недостаточно ресурсов или места|Faltan recursos o espacio
No price|Sans prix|Нет цены|Sin precio
Market sale|Vente au marché|Продажа на рынке|Venta en el mercado
Market cost|Achat au marché|Покупка на рынке|Compra en el mercado
Difference|Écart|Разница|Diferencia
Our Offer Total:|Valeur de notre offre :|Ценность нашего предложения:|Valor de nuestra oferta:
Their Offer Total:|Valeur de leur offre :|Ценность их предложения:|Valor de su oferta:
Our Offer:|Notre offre :|Предлагаем:|Ofrecemos:
Our Demands:|Notre demande :|Запрашиваем:|Pedimos:''' 

BINDING = re.compile(r'(\[[^\]]+\]|\$[^$]+\$|£[^£]+£|§.|\\n)')


def translate(en, lang):
    index = LANGS.index(lang)
    table = {}
    for row in ROWS.splitlines():
        key, fr, ru, es = row.split('|')
        table[key] = (fr, ru, es)[index]
    table['Empire no longer exists ·'] = table['Empire no longer exists'] + ' ·'
    for years in (10, 20, 30):
        table[f'{years} years'] = f"{years} {table['years']}"
    result = {}
    for key, value in en.items():
        parts = BINDING.split(value)
        for i in range(0, len(parts), 2):
            phrase = parts[i].strip()
            if re.search('[a-zA-Z]', phrase):
                if phrase not in table:
                    raise ValueError((lang, key, phrase))
                parts[i] = parts[i].replace(phrase, table[phrase])
        result[key] = ''.join(parts)
    return result
